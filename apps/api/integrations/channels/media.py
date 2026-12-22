"""Multimodal attachment persistence, sample confirmation & private downloads."""

import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from db.models import Attachment, Ticket
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import ForbiddenError, NotFoundError
from apps.api.integrations.channels.voice import transcribe_audio_attachment
from apps.api.knowledge.storage import PrivateObjectStore, validate_and_scan_attachment


class MediaAttachmentService:
    """Handles multimodal upload scanning, Whisper STT, fabric samples & downloads."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._store = PrivateObjectStore(
            settings.local_storage_dir, settings.s3_bucket_name
        )

    def upload_attachment(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        uploaded_by: uuid.UUID | None,
        actor_role: str,
        filename: str,
        content_type: str | None,
        raw_bytes: bytes,
        ticket_id: uuid.UUID | None = None,
        message_id: uuid.UUID | None = None,
        is_fabric_sample: bool = False,
        sample_id: str | None = None,
        storage_location: str | None = None,
        staff_notes: str | None = None,
        simulate_transcription_failure: bool = False,
        mock_transcript: str | None = None,
        mock_language: str | None = None,
        mock_confidence: float | None = None,
        correlation_id: str | None = None,
    ) -> Attachment:
        """Scan, privately store, and optionally transcribe an uploaded media attachment."""
        bind_postgres_tenant_context(session, organisation_id)

        if ticket_id is not None:
            ticket = session.get(Ticket, ticket_id)
            if ticket is None or ticket.organisation_id != organisation_id:
                raise NotFoundError(f"Ticket {ticket_id} not found.")
            if (
                actor_role == "sales_rep"
                and uploaded_by is not None
                and ticket.owner_id != uploaded_by
            ):
                raise ForbiddenError(
                    "Sales representatives cannot attach files to unassigned tickets."
                )

        clean_name, _, mime, digest, media_type = validate_and_scan_attachment(
            filename=filename,
            content_type=content_type,
            raw_bytes=raw_bytes,
            max_bytes=self._settings.max_upload_bytes,
            is_fabric_sample=is_fabric_sample,
        )

        att_id = uuid.uuid4()
        storage_key = self._store.save_attachment_bytes(
            organisation_id=organisation_id,
            attachment_id=att_id,
            filename=clean_name,
            raw_bytes=raw_bytes,
        )

        stt_status = "not_applicable"
        transcript_text: str | None = None
        transcript_language: str | None = None
        transcript_segments: list[dict[str, Any]] | None = None
        uncertain_numbers: list[dict[str, Any]] | None = None
        transcription_error: str | None = None

        if media_type == "audio":
            stt_res = transcribe_audio_attachment(
                raw_bytes=raw_bytes,
                filename=clean_name,
                settings=self._settings,
                simulate_failure=simulate_transcription_failure,
                mock_transcript=mock_transcript,
                mock_language=mock_language,
                mock_confidence=mock_confidence,
            )
            stt_status = stt_res.status
            transcript_text = stt_res.transcript_text
            transcript_language = stt_res.language
            transcript_segments = (
                [asdict(seg) for seg in stt_res.segments] if stt_res.segments else None
            )
            uncertain_numbers = (
                [asdict(u) for u in stt_res.uncertain_numbers]
                if stt_res.uncertain_numbers
                else None
            )
            transcription_error = stt_res.error_message

        requires_confirmation = media_type in {"image", "fabric_sample"}
        resolved_sample_id = sample_id.strip() if sample_id and sample_id.strip() else None
        if media_type == "fabric_sample" and resolved_sample_id is None:
            resolved_sample_id = f"SMP-{str(att_id)[:8].upper()}"

        attachment = Attachment(
            id=att_id,
            organisation_id=organisation_id,
            ticket_id=ticket_id,
            message_id=message_id,
            uploaded_by=uploaded_by,
            media_type=media_type,
            filename=clean_name,
            content_type=mime,
            byte_size=len(raw_bytes),
            sha256=digest,
            storage_key=storage_key,
            transcription_status=stt_status,
            transcript_text=transcript_text,
            transcript_language=transcript_language,
            transcript_segments=transcript_segments,
            uncertain_numbers=uncertain_numbers,
            transcription_error=transcription_error,
            sample_id=resolved_sample_id,
            storage_location=storage_location.strip() if storage_location else None,
            staff_notes=staff_notes.strip() if staff_notes else None,
            confirmation_required=requires_confirmation,
            gsm_confirmed=False,
            composition_confirmed=False,
        )
        session.add(attachment)
        session.flush()

        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=uploaded_by,
            actor_role=actor_role,
            actor_type="human" if uploaded_by else "worker",
            event_type="attachment.uploaded",
            resource_type="attachment",
            resource_id=str(attachment.id),
            ticket_id=ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "media_type": media_type,
                "filename": clean_name,
                "byte_size": len(raw_bytes),
                "transcription_status": stt_status,
                "sample_id": resolved_sample_id,
            },
        )
        return attachment

    def confirm_fabric_sample(
        self,
        session: Session,
        *,
        attachment_id: uuid.UUID,
        principal: AuthPrincipal,
        sample_id: str | None = None,
        storage_location: str | None = None,
        staff_notes: str | None = None,
        gsm_confirmed: bool = True,
        composition_confirmed: bool = True,
        correlation_id: str | None = None,
    ) -> Attachment:
        """Record staff confirmation of fabric composition/GSM & sample metadata."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        att = session.scalar(
            select(Attachment).where(
                Attachment.id == attachment_id,
                Attachment.organisation_id == principal.organisation_id,
            )
        )
        if att is None:
            raise NotFoundError(f"Attachment {attachment_id} not found.")
        if att.ticket_id is not None and principal.role == "sales_rep":
            ticket = session.get(Ticket, att.ticket_id)
            if ticket is None or ticket.owner_id != principal.user_id:
                raise ForbiddenError(
                    "Sales representatives cannot confirm samples on unassigned tickets."
                )

        if sample_id is not None and sample_id.strip():
            att.sample_id = sample_id.strip()
        if storage_location is not None:
            att.storage_location = storage_location.strip() or None
        if staff_notes is not None:
            att.staff_notes = staff_notes.strip() or None
        att.gsm_confirmed = gsm_confirmed
        att.composition_confirmed = composition_confirmed
        if gsm_confirmed and composition_confirmed:
            att.confirmed_by = principal.user_id
            att.confirmed_at = datetime.now(UTC)

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="attachment.sample_confirmed",
            resource_type="attachment",
            resource_id=str(att.id),
            ticket_id=att.ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "sample_id": att.sample_id,
                "storage_location": att.storage_location,
                "gsm_confirmed": att.gsm_confirmed,
                "composition_confirmed": att.composition_confirmed,
            },
        )
        session.commit()
        session.refresh(att)
        return att

    def list_attachments_for_ticket(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID,
    ) -> list[Attachment]:
        """List all attachments on a verified ticket."""
        return list(
            session.scalars(
                select(Attachment)
                .where(
                    Attachment.organisation_id == organisation_id,
                    Attachment.ticket_id == ticket_id,
                )
                .order_by(desc(Attachment.created_at))
            ).all()
        )

    def read_attachment_bytes(
        self,
        session: Session,
        *,
        attachment_id: uuid.UUID,
        principal: AuthPrincipal,
    ) -> tuple[Attachment, bytes]:
        """Enforce tenant and ticket RBAC before serving private media bytes."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        att = session.scalar(
            select(Attachment).where(
                Attachment.id == attachment_id,
                Attachment.organisation_id == principal.organisation_id,
            )
        )
        if att is None:
            raise NotFoundError(f"Attachment {attachment_id} not found.")
        if att.ticket_id is not None and principal.role == "sales_rep":
            ticket = session.get(Ticket, att.ticket_id)
            if ticket is None or ticket.owner_id != principal.user_id:
                raise ForbiddenError(
                    "Sales representatives cannot download attachments for unassigned tickets."
                )

        raw = self._store.read_tenant_object(
            organisation_id=principal.organisation_id,
            storage_key=att.storage_key,
        )
        if raw is None:
            raise NotFoundError("Attachment file content unavailable.")
        return att, raw
