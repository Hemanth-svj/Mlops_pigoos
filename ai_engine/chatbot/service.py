"""End-to-end Farming Assistant Chatbot orchestration service."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ai_engine.chatbot.db_tools import DatabaseQueryResult, query_authorized_farm_data
from ai_engine.chatbot.llm_client import ChatbotLLMClient, LLMProviderError
from ai_engine.chatbot.retriever import RetrievalHit, SwineKnowledgeRetriever
from ai_engine.chatbot.safety import SafetyAssessment, assess_safety
from database.models import User

_RETRIEVER = SwineKnowledgeRetriever()
_LLM_CLIENT = ChatbotLLMClient()


@dataclass
class ChatbotTurnOutput:
    full_reply: str
    mode: str
    model_used: str
    farm_data_section: str | None
    general_guidance_section: str | None
    safety_notice: str | None
    access_warnings: list[str]
    citations: list[dict[str, Any]]
    knowledge_matched: bool


def get_retriever() -> SwineKnowledgeRetriever:
    return _RETRIEVER


def _build_grounded_synthesis(
    *,
    query: str,
    safety: SafetyAssessment,
    db_res: DatabaseQueryResult,
    rag_hits: list[RetrievalHit],
) -> tuple[str | None, str | None, bool]:
    """Assemble strictly grounded General Farming Guidance & unknowns without hallucination."""
    guidance_parts: list[str] = []
    knowledge_matched = bool(rag_hits)

    if safety.hard_refusal_prefix:
        guidance_parts.append(safety.hard_refusal_prefix)

    if rag_hits and not safety.is_prescription_request:
        guidance_parts.append("Based on verified swine husbandry and veterinary references:")
        for hit in rag_hits:
            guidance_parts.append(
                f"**{hit.chunk.doc_title} — {hit.chunk.section_title}**\n{hit.chunk.content}"
            )
    elif rag_hits and safety.is_prescription_request:
        # Provide only non-prescriptive safety/biosecurity context, never drug doses
        safe_hits = [h for h in rag_hits if h.chunk.topic != "feeding_and_nutrition"]
        if safe_hits:
            guidance_parts.append(
                f"**{safe_hits[0].chunk.doc_title} — {safe_hits[0].chunk.section_title}**\n{safe_hits[0].chunk.content}"
            )

    if not db_res.triggered and not db_res.restricted_notices and not rag_hits and not safety.hard_refusal_prefix:
        return (
            "I do not have verified agricultural reference documentation or matching farm database records to answer that question reliably. "
            "I can help with pig breeds, breeding & gestation, farrowing & piglet care, vaccination workflows, feeding & nutrition, biosecurity, housing, disease warning signs, or authorized SK Swine Farm database queries.",
            None,
            False,
        )

    general_section = "\n\n".join(guidance_parts) if guidance_parts else None
    return general_section, db_res.facts_markdown, knowledge_matched


def _build_system_prompt(role: str) -> str:
    return (
        "You are PigFarm AI Assistant for the Digital Farm Management Portal for Implementing Biosecurity.\n"
        f"Current authenticated user role: {role}.\n"
        "STRICT RULES:\n"
        "1. Rely ONLY on the provided [LIVE FARM DATABASE FACTS] and [VERIFIED REFERENCE DOCUMENTS]. Do not invent counts, dates, breeds, or vaccinations.\n"
        "2. Keep [Live Farm Database Facts] clearly separated from [General Agricultural Guidance].\n"
        "3. NEVER diagnose diseases or prescribe medicines, vaccines, or dosages (ml or mg/kg). Always recommend a licensed veterinarian for clinical diagnosis or treatment.\n"
        "4. If the provided context does not contain the answer, clearly say you do not know rather than guessing.\n"
        "5. Never disclose passwords, tokens, private contact numbers, or unauthorized financial/audit information."
    )


def generate_chatbot_response(
    *,
    message: str,
    db: Session,
    current_user: User,
    history: list[dict[str, str]] | None = None,
) -> ChatbotTurnOutput:
    """Process one user turn with RAG, authorized DB queries, safety checks, and LLM synthesis."""
    safety = assess_safety(message)
    db_res = query_authorized_farm_data(message, db=db, current_user=current_user)
    rag_hits = _RETRIEVER.search(message, top_k=3, min_score=0.14)

    general_section, farm_section, knowledge_matched = _build_grounded_synthesis(
        query=message,
        safety=safety,
        db_res=db_res,
        rag_hits=rag_hits,
    )

    citations: list[dict[str, Any]] = []
    seen_cite_keys: set[str] = set()
    for c in db_res.citations:
        key = f"db:{c['source']}"
        if key not in seen_cite_keys:
            seen_cite_keys.add(key)
            citations.append(
                {
                    "type": "database",
                    "title": c["title"],
                    "organization": "SK Swine Farm Portal DB",
                    "section": c["source"],
                    "url": "",
                }
            )
    for hit in rag_hits:
        key = f"rag:{hit.chunk.doc_title}"
        if key not in seen_cite_keys:
            seen_cite_keys.add(key)
            citations.append(
                {
                    "type": "reference",
                    "title": hit.chunk.doc_title,
                    "organization": hit.chunk.organization,
                    "section": hit.chunk.section_title,
                    "url": hit.chunk.url,
                    "relevance_score": hit.score,
                }
            )

    # Assemble deterministic grounded text cleanly
    fallback_blocks: list[str] = []
    if db_res.restricted_notices:
        fallback_blocks.append(
            "**[Access Notice]**\n" + "\n".join(f"- {n}" for n in db_res.restricted_notices)
        )
    if farm_section:
        fallback_blocks.append("**[Live Farm Database]**\n" + farm_section)
    if general_section:
        fallback_blocks.append("**[General Farming Guidance]**\n" + general_section)
    if safety.safety_notice:
        fallback_blocks.append("**[Safety & Veterinary Note]**\n" + safety.safety_notice)
    grounded_text = "\n\n".join(fallback_blocks) if fallback_blocks else "No matching information found."

    # Build LLM prompt context cleanly
    rag_context_text = (
        "\n\n".join(
            f"[{h.chunk.doc_title} | {h.chunk.organization} | {h.chunk.section_title}]\n{h.chunk.content}"
            for h in rag_hits
        )
        or "None retrieved."
    )
    user_prompt = (
        f"USER QUESTION: {message}\n\n"
        f"[LIVE FARM DATABASE FACTS]\n{farm_section or 'No authorized farm database query triggered.'}\n\n"
        f"[ROLE ACCESS RESTRICTIONS]\n"
        + ("\n".join(db_res.restricted_notices) if db_res.restricted_notices else "None")
        + f"\n\n[SAFETY ASSESSMENT]\n{safety.hard_refusal_prefix or 'Normal'}\n{safety.safety_notice or ''}\n\n"
        f"[VERIFIED REFERENCE DOCUMENTS]\n{rag_context_text}"
    )

    llm_res = _LLM_CLIENT.generate(
        system_instruction=_build_system_prompt(current_user.role),
        user_prompt=user_prompt,
        grounded_fallback_text=grounded_text,
        history=history,
    )

    # When an external LLM synthesized prose, preserve our strict structured sections & guardrails
    if llm_res.provider != "grounded_rag":
        general_out = llm_res.text
        if safety.hard_refusal_prefix and safety.hard_refusal_prefix[:40].lower() not in general_out.lower():
            general_out = f"{safety.hard_refusal_prefix}\n\n{general_out}"
        ext_blocks: list[str] = []
        if db_res.restricted_notices:
            ext_blocks.append("**[Access Notice]**\n" + "\n".join(f"- {n}" for n in db_res.restricted_notices))
        if farm_section:
            ext_blocks.append("**[Live Farm Database]**\n" + farm_section)
        ext_blocks.append("**[General Farming Guidance]**\n" + general_out)
        if safety.safety_notice:
            ext_blocks.append("**[Safety & Veterinary Note]**\n" + safety.safety_notice)
        final_reply = "\n\n".join(ext_blocks)
    else:
        general_out = general_section
        final_reply = grounded_text

    return ChatbotTurnOutput(
        full_reply=final_reply,
        mode=llm_res.provider,
        model_used=llm_res.model,
        farm_data_section=farm_section,
        general_guidance_section=general_out,
        safety_notice=safety.safety_notice,
        access_warnings=db_res.restricted_notices,
        citations=citations,
        knowledge_matched=knowledge_matched or db_res.triggered,
    )
