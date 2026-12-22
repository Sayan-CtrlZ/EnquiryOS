"""Restricted append-only audit trail with automatic secret and conversation redaction."""

import uuid
from typing import Any

from db.models import AuditEvent
from sqlalchemy.orm import Session

_REDACTED_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "password",
        "password_hash",
        "new_password",
        "token",
        "token_hash",
        "access_token",
        "refresh_token",
        "api_key",
        "groq_api_key",
        "openai_api_key",
        "gemini_api_key",
        "auth_secret_key",
        "secret",
        "authorization",
        "cookie",
        "raw_text",
        "raw_message",
        "message_text",
        "body",
        "inline_content",
        "phone",
        "sender_phone",
    }
)


def redact_value(value: Any, *, key_hint: str | None = None) -> Any:
    """Recursively scrub secrets, credentials, tokens, and raw message dumps."""
    if key_hint and key_hint.strip().lower() in _REDACTED_FIELD_NAMES:
        return "[REDACTED]"

    if isinstance(value, dict):
        return {
            str(k): redact_value(v, key_hint=str(k))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, str):
        lower = value.lower()
        if "gsk_" in lower or "bearer " in lower or "pbkdf2_sha256$" in lower:
            return "[REDACTED]"
        if len(value) > 280:
            return value[:277] + "..."
    return value


def record_audit_event(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    actor_role: str,
    actor_type: str,
    event_type: str,
    resource_type: str,
    resource_id: str,
    ticket_id: uuid.UUID | None = None,
    correlation_id: str | None = None,
    diff_summary: dict[str, Any] | None = None,
) -> AuditEvent:
    """Append a redacted event entry to the audit_events table."""
    sanitized = redact_value(diff_summary) if diff_summary is not None else None
    event = AuditEvent(
        organisation_id=organisation_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        actor_type=actor_type,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        diff_summary=sanitized,
    )
    session.add(event)
    return event
