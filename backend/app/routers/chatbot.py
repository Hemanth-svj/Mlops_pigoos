"""FastAPI endpoints for the RAG + Live-DB AI Farming Assistant Chatbot."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ai_engine.chatbot.db_tools import get_role_capabilities
from ai_engine.chatbot.llm_client import LLMProviderError, resolve_provider_config
from ai_engine.chatbot.service import generate_chatbot_response, get_retriever
from backend.app.core.permissions import ALL_ROLES, ROLE_ADMIN, ROLE_FARM_MANAGER, require_roles
from backend.app.dependencies import get_db
from backend.app.schemas.chatbot import (
    ChatbotMessageRequest,
    ChatbotStatusResponse,
    ChatbotTurnResponse,
    ChatMessageResponse,
    ChatSessionCreateRequest,
    ChatSessionSummary,
)
from backend.app.services.audit_service import record_audit_log
from database.models import ChatMessage, ChatSession, User

router = APIRouter(prefix="/chatbot", tags=["AI Farming Chatbot"])


def _parse_structured_sections(content: str) -> dict[str, object]:
    """Extract structured sections from persisted assistant markdown cleanly."""
    section_map = {
        "access_notice": [],
        "farm_data_section": None,
        "general_guidance_section": None,
        "safety_notice": None,
    }
    if not content:
        return section_map

    markers = {
        "**[Access Notice]**": "access",
        "**[Live Farm Database]**": "farm",
        "**[General Farming Guidance]**": "guidance",
        "**[Safety & Veterinary Note]**": "safety",
    }
    pattern = r"(\*\*\[(?:Access Notice|Live Farm Database|General Farming Guidance|Safety & Veterinary Note)\]\*\*)"
    parts = re.split(pattern, content)
    if len(parts) == 1:
        section_map["general_guidance_section"] = content.strip()
        return section_map

    current_key: str | None = None
    for part in parts:
        token = part.strip()
        if token in markers:
            current_key = markers[token]
            continue
        if not token or current_key is None:
            continue
        if current_key == "access":
            section_map["access_notice"] = [
                line.lstrip("- ").strip() for line in token.splitlines() if line.strip()
            ]
        elif current_key == "farm":
            section_map["farm_data_section"] = token
        elif current_key == "guidance":
            section_map["general_guidance_section"] = token
        elif current_key == "safety":
            section_map["safety_notice"] = token
    return section_map


def _serialize_message(msg: ChatMessage) -> ChatMessageResponse:
    parsed = _parse_structured_sections(msg.content) if msg.role == "assistant" else {}
    return ChatMessageResponse(
        id=msg.id,
        session_id=msg.session_id,
        role=msg.role,
        content=msg.content,
        citations=msg.citations,
        farm_data_section=parsed.get("farm_data_section"),  # type: ignore[arg-type]
        general_guidance_section=parsed.get("general_guidance_section"),  # type: ignore[arg-type]
        safety_notice=parsed.get("safety_notice"),  # type: ignore[arg-type]
        access_warnings=parsed.get("access_notice") or [],  # type: ignore[arg-type]
        created_at=msg.created_at,
    )


def _get_owned_session(session_id: int, current_user: User, db: Session) -> ChatSession:
    session_obj = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session {session_id} was not found.",
        )
    if session_obj.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you can only view or modify your own chat sessions.",
        )
    return session_obj


@router.get("/status", response_model=ChatbotStatusResponse)
def get_chatbot_status(
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> ChatbotStatusResponse:
    provider, api_key, model, _base_url, _timeout = resolve_provider_config()
    retriever = get_retriever()

    prompts = [
        {
            "category": "Farm Database",
            "label": "Registered Herd Count",
            "prompt": "How many pigs are currently registered in our farm database?",
        },
        {
            "category": "Farm Database",
            "label": "Upcoming Vaccinations",
            "prompt": "Which pigs have upcoming vaccinations in our farm records?",
        },
        {
            "category": "Farm Database",
            "label": "Expected Farrowing",
            "prompt": "Show upcoming expected farrowing dates and breeding records.",
        },
        {
            "category": "Breeding Guide",
            "label": "Heat & Gestation",
            "prompt": "What are the signs of estrus (heat) and standard swine gestation baseline?",
        },
        {
            "category": "Piglet Care",
            "label": "Newborn Piglet Care",
            "prompt": "What are the essentials for newborn piglet care, temperature, and colostrum?",
        },
        {
            "category": "Biosecurity",
            "label": "Pen Disinfection",
            "prompt": "What are the core biosecurity and cleaning procedures before restocking a pen?",
        },
    ]
    if current_user.role in (ROLE_ADMIN, ROLE_FARM_MANAGER):
        prompts.append(
            {
                "category": "Farm Database",
                "label": "Purchase Expenditure",
                "prompt": "Summarize our current farm purchase records and expenditure.",
            }
        )

    return ChatbotStatusResponse(
        active_provider=provider,
        model_name=model,
        external_llm_configured=bool(api_key) and provider != "grounded_rag",
        knowledge_documents_count=retriever.document_count,
        knowledge_chunks_count=len(retriever.chunks),
        user_role=current_user.role,
        role_capabilities=get_role_capabilities(current_user.role),
        suggested_prompts=prompts,
    )


@router.get("/sessions", response_model=list[ChatSessionSummary])
def list_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[ChatSessionSummary]:
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.id.desc())
        .all()
    )
    results: list[ChatSessionSummary] = []
    for s in sessions:
        count = db.query(func.count(ChatMessage.id)).filter(ChatMessage.session_id == s.id).scalar() or 0
        last_msg = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == s.id)
            .order_by(ChatMessage.id.desc())
            .first()
        )
        preview = last_msg.content[:90] if last_msg else None
        results.append(
            ChatSessionSummary(
                id=s.id,
                title=s.title,
                created_at=s.created_at,
                message_count=int(count),
                last_message_preview=preview,
            )
        )
    return results


@router.post("/sessions", response_model=ChatSessionSummary, status_code=status.HTTP_201_CREATED)
def create_chat_session(
    payload: ChatSessionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> ChatSessionSummary:
    title = (payload.title or "Farming Assistant Chat").strip()[:150] or "Farming Assistant Chat"
    session_obj = ChatSession(user_id=current_user.id, title=title)
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)
    return ChatSessionSummary(
        id=session_obj.id,
        title=session_obj.title,
        created_at=session_obj.created_at,
        message_count=0,
        last_message_preview=None,
    )


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
def get_session_messages(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[ChatMessageResponse]:
    _get_owned_session(session_id, current_user, db)
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return [_serialize_message(m) for m in rows]


@router.delete("/sessions/{session_id}/messages", status_code=status.HTTP_200_OK)
def clear_session_messages(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> dict[str, int | str]:
    _get_owned_session(session_id, current_user, db)
    deleted = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    db.commit()
    return {"status": "cleared", "session_id": session_id, "deleted_messages": int(deleted)}


@router.delete("/sessions/{session_id}", status_code=status.HTTP_200_OK)
def delete_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> dict[str, int | str]:
    session_obj = _get_owned_session(session_id, current_user, db)
    db.delete(session_obj)
    db.commit()
    return {"status": "deleted", "session_id": session_id}


@router.post("/message", response_model=ChatbotTurnResponse)
def send_chat_message(
    payload: ChatbotMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> ChatbotTurnResponse:
    clean_text = payload.message.strip()
    if not clean_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message cannot be empty.",
        )

    if payload.session_id is not None:
        session_obj = _get_owned_session(payload.session_id, current_user, db)
    else:
        short_title = clean_text[:60] + ("..." if len(clean_text) > 60 else "")
        session_obj = ChatSession(user_id=current_user.id, title=short_title)
        db.add(session_obj)
        db.flush()

    prior_rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_obj.id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    history_ctx = [{"role": r.role, "content": r.content} for r in prior_rows]

    try:
        turn_out = generate_chatbot_response(
            message=clean_text,
            db=db,
            current_user=current_user,
            history=history_ctx,
        )
    except LLMProviderError as exc:
        db.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail=f"AI assistant provider error ({exc.provider}): {exc.detail}",
        ) from exc

    # Update auto-title if session still holds default name and this is the first turn
    if session_obj.title == "Farming Assistant Chat" and not prior_rows:
        session_obj.title = clean_text[:60] + ("..." if len(clean_text) > 60 else "")

    user_msg = ChatMessage(
        session_id=session_obj.id,
        role="user",
        content=clean_text,
        citations=None,
    )
    assistant_msg = ChatMessage(
        session_id=session_obj.id,
        role="assistant",
        content=turn_out.full_reply,
        citations=turn_out.citations,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="chatbot_query",
        entity_type="chat_session",
        entity_id=str(session_obj.id),
        details={
            "mode": turn_out.mode,
            "role": current_user.role,
            "knowledge_matched": turn_out.knowledge_matched,
            "had_access_warnings": bool(turn_out.access_warnings),
        },
    )
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatbotTurnResponse(
        session_id=session_obj.id,
        session_title=session_obj.title,
        mode=turn_out.mode,
        model_used=turn_out.model_used,
        user_message=_serialize_message(user_msg),
        assistant_message=_serialize_message(assistant_msg),
        knowledge_matched=turn_out.knowledge_matched,
    )
