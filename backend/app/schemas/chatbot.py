"""Pydantic schemas for the AI-Powered Farming Assistant Chatbot endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatCitation(BaseModel):
    type: str = Field(..., description="'database' or 'reference'")
    title: str
    organization: str = ""
    section: str = ""
    url: str = ""
    relevance_score: Optional[float] = None


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    role: str
    content: str
    citations: Optional[list[dict[str, Any]]] = None
    farm_data_section: Optional[str] = None
    general_guidance_section: Optional[str] = None
    safety_notice: Optional[str] = None
    access_warnings: list[str] = Field(default_factory=list)
    created_at: datetime


class ChatSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    message_count: int = 0
    last_message_preview: Optional[str] = None


class ChatSessionCreateRequest(BaseModel):
    title: Optional[str] = Field(default="Farming Assistant Chat", max_length=150)


class ChatbotMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[int] = Field(default=None, ge=1)


class ChatbotTurnResponse(BaseModel):
    session_id: int
    session_title: str
    mode: str
    model_used: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    knowledge_matched: bool


class ChatbotStatusResponse(BaseModel):
    active_provider: str
    model_name: str
    external_llm_configured: bool
    knowledge_documents_count: int
    knowledge_chunks_count: int
    user_role: str
    role_capabilities: dict[str, list[str]]
    suggested_prompts: list[dict[str, str]]
