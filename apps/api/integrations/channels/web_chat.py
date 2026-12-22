"""Scoped Website Chat token management & ordered SSE replay service."""

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from db.models import ChatStreamEvent, Organisation, WebChatSession
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from apps.api.auth.context import bind_postgres_tenant_context
from apps.api.enquiries.errors import UnauthorizedError


def hash_webchat_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a scoped web chat conversation token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_webchat_session(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    external_id: str,
    sender_name: str | None = None,
    buyer_timezone: str = "Asia/Dubai",
    thread_reference: str | None = None,
    ttl_hours: int = 24,
) -> tuple[WebChatSession, str]:
    """Create a scoped conversation token tied strictly to one tenant and thread."""
    bind_postgres_tenant_context(session, organisation_id)
    org = session.get(Organisation, organisation_id)
    if org is None:
        raise UnauthorizedError("Invalid workspace for web chat session.")

    raw_token = f"wchat_{secrets.token_urlsafe(32)}"
    now = datetime.now(UTC)
    resolved_thread = (
        thread_reference.strip()
        if thread_reference and thread_reference.strip()
        else f"webchat-{uuid.uuid4().hex[:10]}"
    )
    chat_session = WebChatSession(
        organisation_id=organisation_id,
        external_id=external_id.strip(),
        thread_reference=resolved_thread,
        buyer_timezone=buyer_timezone.strip() or org.default_timezone,
        sender_name=sender_name.strip() if sender_name else None,
        token_hash=hash_webchat_token(raw_token),
        last_event_seq=0,
        expires_at=now + timedelta(hours=ttl_hours),
    )
    session.add(chat_session)
    session.flush()
    append_stream_event(
        session,
        chat_session=chat_session,
        ticket_id=None,
        event_type="session.connected",
        payload={
            "session_id": str(chat_session.id),
            "thread_reference": chat_session.thread_reference,
        },
        correlation_id=None,
    )
    session.commit()
    session.refresh(chat_session)
    return chat_session, raw_token


def verify_webchat_token(session: Session, raw_token: str) -> WebChatSession:
    """Validate a scoped conversation token and enforce tenant RLS context."""
    cleaned = raw_token.strip()
    if not cleaned:
        raise UnauthorizedError("Missing scoped web chat conversation token.")
    digest = hash_webchat_token(cleaned)
    chat_session = session.scalar(
        select(WebChatSession).where(WebChatSession.token_hash == digest)
    )
    if chat_session is None:
        raise UnauthorizedError("Invalid web chat conversation token.")
    now = datetime.now(UTC)
    expires_at = chat_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise UnauthorizedError("Web chat conversation token expired.")
    bind_postgres_tenant_context(session, chat_session.organisation_id)
    return chat_session


def append_stream_event(
    session: Session,
    *,
    chat_session: WebChatSession,
    ticket_id: uuid.UUID | None,
    event_type: str,
    payload: dict[str, Any],
    correlation_id: str | None,
) -> ChatStreamEvent:
    """Append an ordered SSE event enabling reconnect from Last-Event-ID."""
    max_seq = session.scalar(
        select(func.coalesce(func.max(ChatStreamEvent.seq), 0)).where(
            ChatStreamEvent.session_id == chat_session.id
        )
    )
    next_seq = (max_seq if max_seq is not None else 0) + 1
    ev = ChatStreamEvent(
        organisation_id=chat_session.organisation_id,
        session_id=chat_session.id,
        ticket_id=ticket_id or chat_session.ticket_id,
        seq=next_seq,
        event_type=event_type,
        payload_json=payload,
        correlation_id=correlation_id,
    )
    chat_session.last_event_seq = next_seq
    session.add(ev)
    session.flush()
    return ev


def list_events_after(
    session: Session,
    *,
    chat_session: WebChatSession,
    last_event_id: int = 0,
) -> list[ChatStreamEvent]:
    """Return ordered SSE events after last_event_id without resending older events."""
    return list(
        session.scalars(
            select(ChatStreamEvent)
            .where(
                ChatStreamEvent.session_id == chat_session.id,
                ChatStreamEvent.organisation_id == chat_session.organisation_id,
                ChatStreamEvent.seq > last_event_id,
            )
            .order_by(ChatStreamEvent.seq.asc())
        ).all()
    )


def format_sse_frame(event: ChatStreamEvent) -> str:
    """Serialize one ChatStreamEvent into RFC 8895 Server-Sent Event text."""
    body = {
        "event_id": event.seq,
        "type": event.event_type,
        "ticket_id": str(event.ticket_id) if event.ticket_id else None,
        "correlation_id": event.correlation_id,
        "created_at": event.created_at.isoformat(),
        **event.payload_json,
    }
    return (
        f"id: {event.seq}\n"
        f"event: {event.event_type}\n"
        f"data: {json.dumps(body)}\n\n"
    )
