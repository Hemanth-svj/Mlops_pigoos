"""Failure-safe, privacy-safe rotating JSON Lines inference event logger."""

from __future__ import annotations

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from mlops.monitoring.resource_monitor import get_process_resources

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_PATH = PROJECT_ROOT / "logs" / "inference_events.jsonl"
DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB per file
DEFAULT_BACKUP_COUNT = 5

SENSITIVE_SUBSTRINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "jwt",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "phone",
    "email",
    "image_bytes",
    "raw_image",
    "file_content",
)

_LOGGER_LOCK = threading.Lock()
_HANDLERS_BY_PATH: dict[str, RotatingFileHandler] = {}


def generate_request_id() -> str:
    """Generate a unique opaque request ID."""
    return uuid.uuid4().hex


def sanitize_metadata(extra: dict[str, Any] | None) -> dict[str, Any]:
    """Strip or redact any potentially sensitive keys before writing to logs."""
    if not extra:
        return {}
    cleaned: dict[str, Any] = {}
    for key, val in extra.items():
        key_l = str(key).lower()
        if any(s in key_l for s in SENSITIVE_SUBSTRINGS):
            cleaned[key] = "[REDACTED]"
            continue
        if isinstance(val, (bytes, bytearray)):
            cleaned[key] = "[BINARY_OMITTED]"
        elif isinstance(val, dict):
            cleaned[key] = sanitize_metadata(val)
        elif isinstance(val, (str, int, float, bool)) or val is None:
            cleaned[key] = val
        else:
            cleaned[key] = str(val)[:200]
    return cleaned


def _get_rotating_logger(
    log_path: Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    backup_count: int = DEFAULT_BACKUP_COUNT,
) -> logging.Logger:
    resolved = str(log_path.resolve())
    with _LOGGER_LOCK:
        logger_name = f"pigfarm.inference.{abs(hash(resolved))}"
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        existing = _HANDLERS_BY_PATH.get(resolved)
        if existing is None or existing not in logger.handlers:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                str(log_path),
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            handler.setFormatter(logging.Formatter("%(message)s"))
            logger.handlers.clear()
            logger.addHandler(handler)
            _HANDLERS_BY_PATH[resolved] = handler
        return logger


def build_inference_event(
    *,
    request_id: str,
    endpoint: str,
    model_name: str,
    model_version: str,
    model_status: str,
    inference_latency_ms: float,
    http_status_code: int,
    success: bool,
    error_type: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a validated, privacy-safe JSON-serializable inference event dict."""
    res = get_process_resources()
    event: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": str(request_id),
        "endpoint": str(endpoint),
        "model_name": str(model_name),
        "model_version": str(model_version),
        "model_status": str(model_status),
        "inference_latency_ms": round(max(0.0, float(inference_latency_ms)), 3),
        "http_status_code": int(http_status_code),
        "success": bool(success),
        "error_type": str(error_type) if error_type else None,
        "cpu_percent": res["cpu_percent"],
        "memory_mb": res["memory_mb"],
    }
    sanitized_extra = sanitize_metadata(extra)
    if sanitized_extra:
        event["metadata"] = sanitized_extra
    return event


def log_inference_event(
    *,
    request_id: str,
    endpoint: str,
    model_name: str,
    model_version: str,
    model_status: str,
    inference_latency_ms: float,
    http_status_code: int,
    success: bool,
    error_type: str | None = None,
    extra: dict[str, Any] | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
    max_bytes: int = DEFAULT_MAX_BYTES,
    backup_count: int = DEFAULT_BACKUP_COUNT,
) -> dict[str, Any] | None:
    """Write a single JSONL inference event safely without crashing the caller."""
    try:
        event = build_inference_event(
            request_id=request_id,
            endpoint=endpoint,
            model_name=model_name,
            model_version=model_version,
            model_status=model_status,
            inference_latency_ms=inference_latency_ms,
            http_status_code=http_status_code,
            success=success,
            error_type=error_type,
            extra=extra,
        )
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        logger = _get_rotating_logger(log_path, max_bytes=max_bytes, backup_count=backup_count)
        logger.info(line)
        return event
    except Exception:
        # Logging must never break inference serving.
        return None
