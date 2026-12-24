"""Shared Pydantic schemas for pagination and generic messages."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated list envelope."""

    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class MessageResponse(BaseModel):
    """Simple confirmation message envelope."""

    message: str
    detail: str | None = None
