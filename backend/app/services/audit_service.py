"""Audit logging service with automatic sanitization of sensitive fields."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from database.models import AuditLog

SENSITIVE_KEYS = {
    "password",
    "plain_password",
    "hashed_password",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "secret_key",
    "api_key",
    "authorization",
}


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(k): ("[REDACTED]" if str(k).lower() in SENSITIVE_KEYS else _sanitize_value(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def record_audit_log(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Persist an audit trail entry; redacts any password/token/secret keys."""
    sanitized = _sanitize_value(details) if details is not None else None
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=sanitized,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
