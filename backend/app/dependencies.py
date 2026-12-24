"""Shared FastAPI dependencies."""

from database.base import get_db

__all__ = ["get_db"]
