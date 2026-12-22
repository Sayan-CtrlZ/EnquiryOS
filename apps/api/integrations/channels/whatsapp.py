"""WhatsApp Business inbound adapter: signature verification & media-before-process."""

import base64
import hashlib
import hmac
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from apps.api.config import Settings
from apps.api.enquiries.errors import DomainValidationError, UnauthorizedError
from apps.api.integrations.channels.base import NormalizedInboundEvent
from apps.api.integrations.channels.media import MediaAttachmentService


class WhatsAppMediaItem(BaseModel):
    """Inline or pre-stored media item attached to a WhatsApp webhook message."""

    filename: str = Field(min_length=1, max_length=255)
    content_type: str | None = Field(default=None, max_length=120)
    content_base64: str | None = None
    mock_transcript: str | None = None
    mock_language: str | None = None
    is_fabric_sample: bool = False
    simulate_transcription_failure: bool = False


class WhatsAppInboundPayload(BaseModel):
    """Normalized WhatsApp Business / simulated inbound payload."""

    wa_id: str = Field(min_length=3, max_length=64)
    sender_name: str | None = Field(default=None, max_length=200)
    provider_message_id: str = Field(min_length=1, max_length=255)
    thread_reference: str | None = Field(default=None, max_length=255)
    text: str = Field(default="", max_length=10000)
    buyer_timezone: str | None = Field(default=None, max_length=64)
    reference_time: datetime | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    media_items: list[WhatsAppMediaItem] = Field(default_factory=list)


def get_whatsapp_adapter_status(settings: Settings) -> dict[str, Any]:
    """Return WhatsApp adapter configuration metadata without leaking tokens."""
    live_ready = bool(
        settings.whatsapp_access_token.strip()
        and settings.whatsapp_app_secret.strip()
        and settings.whatsapp_phone_number_id.strip()
    )
    return {
        "channel": "whatsapp",
        "mode": "live_cloud_api" if live_ready else "simulated_adapter",
        "signature_secret_configured": bool(settings.whatsapp_app_secret.strip()),
        "phone_number_id": settings.whatsapp_phone_number_id.strip() or None,
    }


def verify_whatsapp_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Verify Meta/WhatsApp X-Hub-Signature-256 HMAC header in constant time."""
    if not app_secret.strip():
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        raise UnauthorizedError("Missing or invalid X-Hub-Signature-256 header.")
    expected = (
        "sha256="
        + hmac.new(
            app_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
    )
    if not hmac.compare_digest(expected, signature_header.strip()):
        raise UnauthorizedError("WhatsApp webhook signature mismatch.")
    return True


def normalize_whatsapp_inbound(
    session: Session,
    *,
    payload: WhatsAppInboundPayload,
    organisation_id: uuid.UUID,
    uploaded_by: uuid.UUID | None,
    actor_role: str,
    settings: Settings,
    correlation_id: str | None,
) -> NormalizedInboundEvent:
    """Persist media attachments BEFORE downstream extraction & normalize message."""
    persisted_file_ids = list(payload.attachment_ids)
    transcripts: list[str] = []
    media_svc = MediaAttachmentService(settings)

    for item in payload.media_items:
        if not item.content_base64:
            raise DomainValidationError(
                f"WhatsApp media item '{item.filename}' is missing content_base64."
            )
        try:
            raw_bytes = base64.b64decode(item.content_base64, validate=True)
        except Exception as exc:
            raise DomainValidationError(
                f"Invalid base64 encoding for WhatsApp media '{item.filename}'."
            ) from exc

        att = media_svc.upload_attachment(
            session,
            organisation_id=organisation_id,
            uploaded_by=uploaded_by,
            actor_role=actor_role,
            filename=item.filename,
            content_type=item.content_type,
            raw_bytes=raw_bytes,
            is_fabric_sample=item.is_fabric_sample,
            simulate_transcription_failure=item.simulate_transcription_failure,
            mock_transcript=item.mock_transcript,
            mock_language=item.mock_language,
            correlation_id=correlation_id,
        )
        persisted_file_ids.append(str(att.id))
        if att.transcript_text:
            transcripts.append(att.transcript_text)

    combined_parts = [p for p in [payload.text.strip(), *transcripts] if p]
    resolved_text = "\n".join(combined_parts) or (
        "Inbound WhatsApp voice/media attachment received (requires manual review)."
    )

    return NormalizedInboundEvent(
        channel="whatsapp",
        external_id=payload.wa_id.strip(),
        provider_message_id=payload.provider_message_id.strip(),
        thread_reference=(
            payload.thread_reference.strip()
            if payload.thread_reference and payload.thread_reference.strip()
            else None
        ),
        text=resolved_text,
        file_ids=persisted_file_ids,
        buyer_timezone=payload.buyer_timezone,
        reference_time=payload.reference_time,
        sender_name=payload.sender_name.strip() if payload.sender_name else None,
        sender_phone=payload.wa_id.strip(),
        metadata={
            "wa_id": payload.wa_id.strip(),
            "persisted_before_processing": True,
            "media_count": len(payload.media_items),
        },
    )
