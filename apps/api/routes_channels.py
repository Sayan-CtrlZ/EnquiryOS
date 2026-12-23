"""Module 06 multimodal attachment, channel adapter, SSE & outbox HTTP routes."""

import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

from db.models import Attachment, Organisation, PilotControl, Ticket
from fastapi import APIRouter, File, Form, Header, Query, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from apps.api.auth.context import require_quote_approver
from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.enquiries.errors import DomainValidationError, ForbiddenError, NotFoundError
from apps.api.enquiries.ticket_schemas import (
    AttachmentSummary,
    IngestMessageRequest,
    IngestMessageResponse,
    OutboxMessageSummary,
)
from apps.api.enquiries.ticket_service import TicketService, _attachment_to_summary
from apps.api.integrations.channels.email_adapter import (
    EmailInboundPayload,
    get_gmail_adapter_status,
    normalize_email_inbound,
)
from apps.api.integrations.channels.media import MediaAttachmentService
from apps.api.integrations.channels.web_chat import (
    append_stream_event,
    create_webchat_session,
    format_sse_frame,
    list_events_after,
    verify_webchat_token,
)
from apps.api.integrations.channels.whatsapp import (
    WhatsAppInboundPayload,
    get_whatsapp_adapter_status,
    normalize_whatsapp_inbound,
    verify_whatsapp_signature,
)
from apps.api.integrations.outbox import OutboxService, outbox_to_summary

router = APIRouter(prefix="/v1", tags=["module06-multimodal"])


class SampleConfirmRequest(BaseModel):
    """Staff confirmation payload for physical fabric sample GSM and composition."""

    sample_id: str | None = Field(default=None, max_length=120)
    storage_location: str | None = Field(default=None, max_length=200)
    staff_notes: str | None = Field(default=None, max_length=1000)
    gsm_confirmed: bool = True
    composition_confirmed: bool = True


class WebChatSessionCreateRequest(BaseModel):
    """Create a scoped conversation token for Website Chat widget."""

    external_id: str = Field(min_length=1, max_length=255)
    sender_name: str | None = Field(default=None, max_length=200)
    buyer_timezone: str = Field(default="Asia/Dubai", max_length=64)
    thread_reference: str | None = Field(default=None, max_length=255)


class WebChatSessionResponse(BaseModel):
    """Issued scoped WebChat session token & stream parameters."""

    session_id: uuid.UUID
    thread_reference: str
    conversation_token: str
    last_event_id: int
    expires_at: str


class WebChatMessageRequest(BaseModel):
    """Buyer chat message submitted with a scoped conversation token."""

    provider_message_id: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=1, max_length=10000)
    file_ids: list[str] = Field(default_factory=list)
    provider: str | None = None


class WebChatMessageResponse(BaseModel):
    """Result of WebChat message intake plus latest SSE event ID."""

    session_id: uuid.UUID
    ticket_id: uuid.UUID
    job_id: str
    deduplicated: bool
    stage: str
    revision: int
    last_event_id: int


class EmailInboundResponse(BaseModel):
    """Email webhook acceptance status (ingested or ignored loop/auto-reply)."""

    ignored: bool = False
    reason: str | None = None
    ticket_id: uuid.UUID | None = None
    job_id: str | None = None
    deduplicated: bool = False
    stage: str | None = None
    revision: int | None = None
    quoted_text_separated: bool = False
    suggested_match_ticket_id: uuid.UUID | None = None


class OutboxDispatchRequest(BaseModel):
    """Optional dispatch simulation flags."""

    simulate_timeout: bool = False


class OutboxReconcileRequest(BaseModel):
    """Reconciliation result confirming provider state before retry."""

    provider_confirmed_sent: bool
    provider_message_id: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=500)


class OutboxManualSentRequest(BaseModel):
    """Staff confirmation after manual delivery from manual_queue."""

    note: str | None = Field(default=None, max_length=500)


@router.get("/channels/status")
def get_channels_status(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> dict[str, Any]:
    """Return channel adapter readiness and manual outbox queue count (no secrets)."""
    org = db.get(Organisation, principal.organisation_id)
    pilot_ctrl = db.scalar(
        select(PilotControl).where(PilotControl.organisation_id == principal.organisation_id)
    )
    external_enabled = settings.enable_external_sends or (
        org is not None and org.external_sends_enabled
    )
    if pilot_ctrl is not None and (
        pilot_ctrl.kill_switch_active or pilot_ctrl.rollout_stage != "limited_approved_sends"
    ):
        external_enabled = False
    manual_items = OutboxService(settings).list_outbox(
        db,
        organisation_id=principal.organisation_id,
        status_filter="manual_queue",
    )
    return {
        "external_sends_enabled": external_enabled,
        "stt_backend": settings.stt_backend,
        "whisper_model_size": settings.whisper_model_size,
        "manual_queue_count": len(manual_items),
        "channels": {
            "web_chat": {"channel": "web_chat", "mode": "sse_scoped_tokens", "ready": True},
            "email": get_gmail_adapter_status(settings),
            "voice": {
                "channel": "voice",
                "backend": settings.stt_backend,
                "languages_tested": ["en", "hi", "hinglish"],
                "ready": True,
            },
            "whatsapp": get_whatsapp_adapter_status(settings),
        },
    }


@router.post(
    "/attachments",
    response_model=AttachmentSummary,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    file: Annotated[UploadFile, File(...)],
    ticket_id: Annotated[uuid.UUID | None, Form()] = None,
    is_fabric_sample: Annotated[bool, Form()] = False,
    sample_id: Annotated[str | None, Form()] = None,
    storage_location: Annotated[str | None, Form()] = None,
    staff_notes: Annotated[str | None, Form()] = None,
    simulate_transcription_failure: Annotated[bool, Form()] = False,
    mock_transcript: Annotated[str | None, Form()] = None,
    mock_language: Annotated[str | None, Form()] = None,
    mock_confidence: Annotated[float | None, Form()] = None,
) -> AttachmentSummary:
    """Validate, scan, store privately, and transcribe multimodal audio/image/sample uploads."""
    raw_bytes = await file.read()
    service = MediaAttachmentService(settings)
    att = service.upload_attachment(
        db,
        organisation_id=principal.organisation_id,
        uploaded_by=principal.user_id,
        actor_role=principal.role,
        filename=file.filename or "attachment.bin",
        content_type=file.content_type,
        raw_bytes=raw_bytes,
        ticket_id=ticket_id,
        is_fabric_sample=is_fabric_sample,
        sample_id=sample_id,
        storage_location=storage_location,
        staff_notes=staff_notes,
        simulate_transcription_failure=simulate_transcription_failure,
        mock_transcript=mock_transcript,
        mock_language=mock_language,
        mock_confidence=mock_confidence,
        correlation_id=correlation_id,
    )
    db.commit()
    db.refresh(att)
    return _attachment_to_summary(att)


@router.get("/attachments", response_model=list[AttachmentSummary])
def list_attachments(
    principal: CurrentPrincipal,
    db: DbSession,
    ticket_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[AttachmentSummary]:
    """List tenant-scoped multimodal attachments filtered optionally by ticket."""
    stmt = select(Attachment).where(Attachment.organisation_id == principal.organisation_id)
    if ticket_id is not None:
        if principal.role == "sales_rep":
            ticket = db.get(Ticket, ticket_id)
            if ticket is None or ticket.organisation_id != principal.organisation_id:
                raise NotFoundError(f"Ticket {ticket_id} not found.")
            if ticket.owner_id != principal.user_id:
                raise ForbiddenError(
                    "Sales representatives cannot inspect unassigned ticket attachments."
                )
        stmt = stmt.where(Attachment.ticket_id == ticket_id)
    rows = db.scalars(stmt.order_by(Attachment.created_at.desc())).all()
    if principal.role == "sales_rep" and ticket_id is None:
        owned_ids = set(
            db.scalars(
                select(Ticket.id).where(
                    Ticket.organisation_id == principal.organisation_id,
                    Ticket.owner_id == principal.user_id,
                )
            ).all()
        )
        rows = [r for r in rows if r.ticket_id is None or r.ticket_id in owned_ids]
    return [_attachment_to_summary(r) for r in rows]


@router.get("/attachments/{attachment_id}", response_model=AttachmentSummary)
def get_attachment(
    attachment_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
) -> AttachmentSummary:
    """Return metadata, Whisper transcript/timestamps & confirmation flags for an attachment."""
    att = db.scalar(
        select(Attachment).where(
            Attachment.id == attachment_id,
            Attachment.organisation_id == principal.organisation_id,
        )
    )
    if att is None:
        raise NotFoundError(f"Attachment {attachment_id} not found.")
    if att.ticket_id is not None and principal.role == "sales_rep":
        ticket = db.get(Ticket, att.ticket_id)
        if ticket is None or ticket.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives cannot inspect unassigned attachments.")
    return _attachment_to_summary(att)


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> Response:
    """Serve private attachment bytes inside verified tenant & ticket ownership boundaries."""
    att, raw_bytes = MediaAttachmentService(settings).read_attachment_bytes(
        db,
        attachment_id=attachment_id,
        principal=principal,
    )
    return Response(
        content=raw_bytes,
        media_type=att.content_type,
        headers={"Content-Disposition": f'inline; filename="{att.filename}"'},
    )


@router.patch("/attachments/{attachment_id}/sample", response_model=AttachmentSummary)
def confirm_fabric_sample(
    attachment_id: uuid.UUID,
    payload: SampleConfirmRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> AttachmentSummary:
    """Confirm physical fabric sample composition/GSM and update ticket readiness."""
    att = MediaAttachmentService(settings).confirm_fabric_sample(
        db,
        attachment_id=attachment_id,
        principal=principal,
        sample_id=payload.sample_id,
        storage_location=payload.storage_location,
        staff_notes=payload.staff_notes,
        gsm_confirmed=payload.gsm_confirmed,
        composition_confirmed=payload.composition_confirmed,
        correlation_id=correlation_id,
    )
    if att.ticket_id is not None and att.gsm_confirmed and att.composition_confirmed:
        ticket = db.get(Ticket, att.ticket_id)
        if ticket is not None and ticket.stage == "clarifying":
            svc = TicketService(settings)
            _, _, is_complete = svc._evaluate_ticket_readiness(
                db, ticket, raw_text="\n".join(m.raw_text for m in ticket.messages)
            )
            if is_complete:
                ticket.stage = "ready"
                ticket.next_action = (
                    "Fabric sample confirmed; all fields complete for quotation draft."
                )
                ticket.revision += 1
                db.commit()
    return _attachment_to_summary(att)


@router.post(
    "/channels/webchat/session",
    response_model=WebChatSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_webchat_token_session(
    payload: WebChatSessionCreateRequest,
    principal: CurrentPrincipal,
    db: DbSession,
) -> WebChatSessionResponse:
    """Issue a scoped Website Chat conversation token for one buyer thread."""
    chat_session, raw_token = create_webchat_session(
        db,
        organisation_id=principal.organisation_id,
        external_id=payload.external_id,
        sender_name=payload.sender_name,
        buyer_timezone=payload.buyer_timezone,
        thread_reference=payload.thread_reference,
    )
    return WebChatSessionResponse(
        session_id=chat_session.id,
        thread_reference=chat_session.thread_reference,
        conversation_token=raw_token,
        last_event_id=chat_session.last_event_seq,
        expires_at=chat_session.expires_at.isoformat(),
    )


@router.post(
    "/channels/webchat/messages",
    response_model=WebChatMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def post_webchat_message(
    payload: WebChatMessageRequest,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    x_webchat_token: Annotated[str, Header(alias="X-WebChat-Token")],
) -> WebChatMessageResponse:
    """Ingest a buyer chat message authenticated only by its scoped conversation token."""
    chat_session = verify_webchat_token(db, x_webchat_token)
    append_stream_event(
        db,
        chat_session=chat_session,
        ticket_id=chat_session.ticket_id,
        event_type="message.received",
        payload={"provider_message_id": payload.provider_message_id, "status": "queued"},
        correlation_id=correlation_id,
    )
    provider_choice = payload.provider if payload.provider in {"mock", "groq"} else None
    ingest_req = IngestMessageRequest(
        channel="web_chat",
        external_id=chat_session.external_id,
        provider_message_id=payload.provider_message_id,
        text=payload.text,
        thread_reference=chat_session.thread_reference,
        file_ids=payload.file_ids,
        buyer_timezone=chat_session.buyer_timezone,
        sender_name=chat_session.sender_name,
        provider=provider_choice,  # type: ignore[arg-type]
    )
    res = TicketService(settings).ingest_message(
        db,
        ingest_req,
        organisation_id=chat_session.organisation_id,
        principal=None,
        correlation_id=correlation_id,
    )
    chat_session.ticket_id = res.ticket_id
    append_stream_event(
        db,
        chat_session=chat_session,
        ticket_id=res.ticket_id,
        event_type="extraction.completed",
        payload={
            "ticket_id": str(res.ticket_id),
            "stage": res.stage,
            "revision": res.revision,
            "deduplicated": res.deduplicated,
            "intent": res.intent,
        },
        correlation_id=correlation_id,
    )
    db.commit()
    db.refresh(chat_session)
    return WebChatMessageResponse(
        session_id=chat_session.id,
        ticket_id=res.ticket_id,
        job_id=res.job_id,
        deduplicated=res.deduplicated,
        stage=res.stage,
        revision=res.revision,
        last_event_id=chat_session.last_event_seq,
    )


@router.get("/channels/webchat/stream")
async def stream_webchat_events(
    db: DbSession,
    token: Annotated[str | None, Query()] = None,
    x_webchat_token: Annotated[str | None, Header(alias="X-WebChat-Token")] = None,
    last_event_id_header: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id_query: Annotated[int | None, Query(alias="last_event_id")] = None,
) -> StreamingResponse:
    """Stream processing SSE events strictly after Last-Event-ID without message replay."""
    resolved_token = x_webchat_token or token or ""
    chat_session = verify_webchat_token(db, resolved_token)
    cursor = 0
    if last_event_id_query is not None:
        cursor = max(0, last_event_id_query)
    elif last_event_id_header and last_event_id_header.strip().isdigit():
        cursor = max(0, int(last_event_id_header.strip()))

    events = list_events_after(db, chat_session=chat_session, last_event_id=cursor)

    async def event_generator() -> AsyncIterator[str]:
        if not events:
            yield f'event: stream.caught_up\ndata: {{"after_event_id": {cursor}}}\n\n'
            return
        for ev in events:
            yield format_sse_frame(ev)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.post(
    "/channels/email/inbound",
    response_model=EmailInboundResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def receive_email_inbound(
    payload: EmailInboundPayload,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> EmailInboundResponse:
    """Normalize Gmail/email payload, strip reply chains/signatures, & prevent auto-loops."""
    normalized = normalize_email_inbound(payload, settings=settings)
    if normalized.ignore_reason is not None:
        return EmailInboundResponse(
            ignored=True,
            reason=normalized.ignore_reason,
            quoted_text_separated=bool(normalized.quoted_text),
        )

    res = TicketService(settings).ingest_message(
        db,
        IngestMessageRequest(
            channel=normalized.channel,
            external_id=normalized.external_id,
            provider_message_id=normalized.provider_message_id,
            text=normalized.text,
            quoted_text=normalized.quoted_text,
            metadata=normalized.metadata,
            thread_reference=normalized.thread_reference,
            file_ids=normalized.file_ids,
            buyer_timezone=normalized.buyer_timezone,
            reference_time=normalized.reference_time,
            sender_name=normalized.sender_name,
            provider=payload.provider,
        ),
        principal=principal,
        correlation_id=correlation_id,
    )
    return EmailInboundResponse(
        ignored=False,
        ticket_id=res.ticket_id,
        job_id=res.job_id,
        deduplicated=res.deduplicated,
        stage=res.stage,
        revision=res.revision,
        quoted_text_separated=bool(normalized.quoted_text),
        suggested_match_ticket_id=res.suggested_match_ticket_id,
    )


@router.post(
    "/channels/whatsapp/webhook",
    response_model=IngestMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def receive_whatsapp_webhook(
    request: Request,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    x_hub_signature_256: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> IngestMessageResponse:
    """Verify WhatsApp signature, store media BEFORE processing, and ingest safely."""
    raw_body = await request.body()
    verify_whatsapp_signature(
        raw_body=raw_body,
        signature_header=x_hub_signature_256,
        app_secret=settings.whatsapp_app_secret,
    )
    payload = WhatsAppInboundPayload.model_validate_json(raw_body)
    normalized = normalize_whatsapp_inbound(
        db,
        payload=payload,
        organisation_id=principal.organisation_id,
        uploaded_by=principal.user_id,
        actor_role=principal.role,
        settings=settings,
        correlation_id=correlation_id,
    )
    return TicketService(settings).ingest_message(
        db,
        IngestMessageRequest(
            channel=normalized.channel,
            external_id=normalized.external_id,
            provider_message_id=normalized.provider_message_id,
            text=normalized.text,
            metadata=normalized.metadata,
            thread_reference=normalized.thread_reference,
            file_ids=normalized.file_ids,
            buyer_timezone=normalized.buyer_timezone,
            reference_time=normalized.reference_time,
            sender_name=normalized.sender_name,
            sender_phone=normalized.sender_phone,
        ),
        principal=principal,
        correlation_id=correlation_id,
    )


@router.get("/outbox", response_model=list[OutboxMessageSummary])
def list_outbox_messages(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    ticket_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> list[OutboxMessageSummary]:
    """List transactional outbox & manual send queue records for caller's organisation."""
    items = OutboxService(settings).list_outbox(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
        status_filter=status_filter,
    )
    if principal.role == "sales_rep":
        owned_ids = set(
            db.scalars(
                select(Ticket.id).where(
                    Ticket.organisation_id == principal.organisation_id,
                    Ticket.owner_id == principal.user_id,
                )
            ).all()
        )
        items = [it for it in items if it.ticket_id is None or it.ticket_id in owned_ids]
    return [outbox_to_summary(it) for it in items]


@router.post("/outbox/{outbox_id}/dispatch", response_model=OutboxMessageSummary)
def dispatch_outbox_message(
    outbox_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    payload: OutboxDispatchRequest | None = None,
) -> OutboxMessageSummary:
    """Retry dispatching a queued outbox item; blocked on un-reconciled timeouts."""
    require_quote_approver(principal)
    if payload is not None and not isinstance(payload, OutboxDispatchRequest):
        raise DomainValidationError("Invalid dispatch payload.")
    row = OutboxService(settings).dispatch_item(
        db,
        outbox_id=outbox_id,
        principal=principal,
        simulate_timeout=payload.simulate_timeout if payload else False,
        correlation_id=correlation_id,
    )
    return outbox_to_summary(row)


@router.post("/outbox/{outbox_id}/reconcile", response_model=OutboxMessageSummary)
def reconcile_outbox_message(
    outbox_id: uuid.UUID,
    payload: OutboxReconcileRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> OutboxMessageSummary:
    """Reconcile uncertain timeout delivery state before any retry."""
    require_quote_approver(principal)
    row = OutboxService(settings).reconcile_item(
        db,
        outbox_id=outbox_id,
        principal=principal,
        provider_confirmed_sent=payload.provider_confirmed_sent,
        provider_message_id=payload.provider_message_id,
        note=payload.note,
        correlation_id=correlation_id,
    )
    return outbox_to_summary(row)


@router.post("/outbox/{outbox_id}/manual-sent", response_model=OutboxMessageSummary)
def mark_outbox_manual_sent(
    outbox_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    payload: OutboxManualSentRequest | None = None,
) -> OutboxMessageSummary:
    """Mark an item in manual_queue as sent manually by authorized staff."""
    require_quote_approver(principal)
    row = OutboxService(settings).mark_manual_sent(
        db,
        outbox_id=outbox_id,
        principal=principal,
        note=payload.note if payload else None,
        correlation_id=correlation_id,
    )
    return outbox_to_summary(row)
