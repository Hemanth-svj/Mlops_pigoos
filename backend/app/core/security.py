"""Password hashing, JWT creation/validation, and token revocation utilities."""

from __future__ import annotations

import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from jwt import InvalidTokenError

from backend.app.core.config import settings

ALGORITHM = "HS256"
_PLACEHOLDER_PREFIX = "dev-only-insecure-placeholder"
_CHANGE_ME_PREFIX = "CHANGE_ME"
_RUNTIME_DEV_SECRET: str | None = None

# In-memory revoked token store: {jti: expiration_epoch_seconds}
_REVOKED_JTIS: dict[str, float] = {}


def _get_signing_key() -> str:
    """Return signing key from settings without hardcoding production secrets."""
    global _RUNTIME_DEV_SECRET
    key = (settings.SECRET_KEY or "").strip()
    is_placeholder = (
        not key
        or key.startswith(_PLACEHOLDER_PREFIX)
        or key.startswith(_CHANGE_ME_PREFIX)
    )
    if is_placeholder:
        if settings.APP_ENV.lower() == "production":
            raise RuntimeError(
                "SECRET_KEY must be configured via environment variables in production."
            )
        if _RUNTIME_DEV_SECRET is None:
            _RUNTIME_DEV_SECRET = secrets.token_urlsafe(32)
        return _RUNTIME_DEV_SECRET
    return key


def hash_password(plain_password: str) -> str:
    """Hash a password using bcrypt with a fresh salt."""
    password_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def _prune_revoked_tokens() -> None:
    now = time.time()
    expired = [jti for jti, exp_ts in _REVOKED_JTIS.items() if exp_ts <= now]
    for jti in expired:
        _REVOKED_JTIS.pop(jti, None)


def revoke_token(jti: str, exp_timestamp: float | int) -> None:
    """Mark a JWT ID as revoked until its natural expiration."""
    _prune_revoked_tokens()
    _REVOKED_JTIS[jti] = float(exp_timestamp)


def is_token_revoked(jti: str) -> bool:
    """Check whether a JWT ID has been logged out / revoked."""
    _prune_revoked_tokens()
    return jti in _REVOKED_JTIS


def create_access_token(
    *,
    subject: str,
    user_id: int,
    role: str,
    expires_minutes: int | None = None,
) -> tuple[str, str, int]:
    """Generate a signed JWT access token. Returns (token, jti, expires_in_seconds)."""
    ttl_minutes = expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    expire_at = now + timedelta(minutes=ttl_minutes)
    jti = uuid.uuid4().hex

    payload: dict[str, Any] = {
        "sub": subject,
        "uid": user_id,
        "role": role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
    }
    token = jwt.encode(payload, _get_signing_key(), algorithm=ALGORITHM)
    return token, jti, ttl_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token, checking signature, expiry, and revocation."""
    payload = jwt.decode(token, _get_signing_key(), algorithms=[ALGORITHM])
    jti = payload.get("jti")
    if not jti or is_token_revoked(str(jti)):
        raise InvalidTokenError("Token has been revoked.")
    return payload
