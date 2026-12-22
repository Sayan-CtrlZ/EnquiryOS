"""Pydantic v2 schemas for persistent Module 02 messages, tickets, history, and quotes."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from apps.api.enquiries.schemas import ExtractedEnquiryFields, ValidationIssue
from apps.api.quotes.schemas import DecimalStr, QuoteExclusions
from apps.api.workflow.schemas import ApprovalRecordSummary, WorkflowRunDetail

TicketStage = Literal[
    "new",
    "clarifying",
    "ready",
    "in_review",
    "approved",
    "sent",
    "closed",
]
ClosedOutcome = Literal["won", "lost", "withdrawn"]


class IngestMessageRequest(BaseModel):
    """Payload for POST /v1/messages (idempotent inbound intake)."""

    channel: str = Field(min_length=1, max_length=40)
    external_id: str = Field(min_length=1, max_length=255)
    provider_message_id: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=1, max_length=10000)
    thread_reference: str | None = Field(default=None, max_length=255)
    file_ids: list[str] = []
    buyer_timezone: str | None = Field(default=None, max_length=64)
    reference_time: datetime | None = None
    sender_name: str | None = Field(default=None, max_length=200)
    sender_phone: str | None = Field(default=None, max_length=64)
    quoted_text: str | None = Field(default=None, max_length=15000)
    metadata: dict[str, Any] | None = None
    provider: Literal["mock", "groq"] | None = None
    simulate_timeout: bool = False
    simulate_transcription_failure: bool = False

    @field_validator("text", "channel", "external_id", "provider_message_id")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field cannot be empty or whitespace only.")
        return value.strip() if len(value) <= 255 else value


class IngestMessageResponse(BaseModel):
    """202 Accepted response returning stable ticket and job IDs."""

    ticket_id: uuid.UUID
    job_id: str
    deduplicated: bool
    stage: TicketStage
    revision: int
    reopen_prompt_pending: bool = False
    suggested_match_ticket_id: uuid.UUID | None = None
    workflow_run_id: str | None = None
    intent: str | None = None


class AttachmentSummary(BaseModel):
    """Multimodal attachment, transcription, and sample confirmation summary."""

    id: uuid.UUID
    ticket_id: uuid.UUID | None = None
    message_id: uuid.UUID | None = None
    media_type: str
    filename: str
    content_type: str
    byte_size: int
    sha256: str
    transcription_status: str
    transcript_text: str | None = None
    transcript_language: str | None = None
    transcript_segments: list[dict[str, Any]] | None = None
    uncertain_numbers: list[dict[str, Any]] | None = None
    transcription_error: str | None = None
    sample_id: str | None = None
    storage_location: str | None = None
    staff_notes: str | None = None
    confirmation_required: bool = False
    gsm_confirmed: bool = False
    composition_confirmed: bool = False
    confirmed_at: datetime | None = None
    created_at: datetime


class OutboxMessageSummary(BaseModel):
    """Transactional outbound delivery queue item."""

    id: uuid.UUID
    ticket_id: uuid.UUID | None = None
    quote_id: uuid.UUID | None = None
    idempotency_key: str
    channel: str
    recipient: str
    subject: str | None = None
    body_text: str
    status: str
    attempts: int
    provider_message_id: str | None = None
    provider_response: dict[str, Any] | None = None
    error_message: str | None = None
    reconciled_at: datetime | None = None
    sent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class MessageRecord(BaseModel):
    """Immutable buyer/staff message stored on a ticket."""

    id: uuid.UUID
    channel: str
    provider_message_id: str
    external_id: str
    thread_reference: str | None = None
    direction: str
    raw_text: str
    quoted_text: str | None = None
    metadata_json: dict[str, Any] | None = None
    buyer_timezone: str
    job_id: str
    processing_status: str
    created_at: datetime


class FieldHistoryRecord(BaseModel):
    """Audit trail entry for a field extraction, correction, or invalidation."""

    id: uuid.UUID
    field_name: str
    old_value: Any = None
    new_value: Any = None
    source_message_id: uuid.UUID | None = None
    evidence_span: str | None = None
    author_type: str
    author_id: str | None = None
    confirmation_status: str
    reason: str | None = None
    created_at: datetime


class PersistedQuoteLine(BaseModel):
    """Persisted quote line record."""

    id: uuid.UUID
    sku: str
    size: str
    quantity: int
    available_units: int
    shortfall_units: int
    unit_rate: DecimalStr
    line_total: DecimalStr
    currency: str
    rate_version: str


class PersistedQuoteSummary(BaseModel):
    """Versioned quote persisted in PostgreSQL."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    ticket_revision: int
    quote_revision: int
    status: str
    matched_sku: str | None = None
    goods_subtotal: DecimalStr
    discount_total: DecimalStr = Decimal("0.00")
    currency: str
    exclusions: QuoteExclusions
    stock_checked_at: datetime | None = None
    pdf_ready: bool = False
    approval_snapshot_hash: str | None = None
    approved_recipient: str | None = None
    terms_summary: str | None = None
    is_valid: bool
    invalidation_reason: str | None = None
    approved_by: str | None = None
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    sent_at: datetime | None = None
    delivery_channel: str | None = None
    delivery_simulation_id: str | None = None
    outbox_id: uuid.UUID | None = None
    outbox_status: str | None = None
    created_at: datetime
    lines: list[PersistedQuoteLine] = []
    approvals: list[ApprovalRecordSummary] = []


class TicketListItem(BaseModel):
    """Summary card/row for persistent tickets."""

    id: uuid.UUID
    stage: TicketStage
    owner_name: str | None = None
    customer_name: str | None = None
    channel: str | None = None
    thread_reference: str | None = None
    next_action: str
    due_date: date | None = None
    revision: int
    product: str | None = None
    requested_total_units: int | None = None
    active_quote_subtotal: DecimalStr | None = None
    active_quote_currency: str | None = None
    reopen_prompt_pending: bool = False
    suggested_match_ticket_id: uuid.UUID | None = None
    updated_at: datetime


class TicketDetailResponse(BaseModel):
    """Full ticket view returned by GET /v1/tickets/{id}."""

    id: uuid.UUID
    organisation_id: uuid.UUID
    stage: TicketStage
    intent: str
    owner_id: uuid.UUID | None = None
    owner_name: str | None = None
    customer_name: str | None = None
    next_action: str
    due_date: date | None = None
    revision: int
    thread_reference: str | None = None
    closed_outcome: str | None = None
    closed_reason: str | None = None
    reopen_prompt_pending: bool = False
    suggested_match_ticket_id: uuid.UUID | None = None
    suggested_match_reason: str | None = None
    buyer_timezone: str
    fields: ExtractedEnquiryFields
    issues: list[ValidationIssue] = []
    clarification_question: str | None = None
    permitted_actions: list[str] = []
    messages: list[MessageRecord] = []
    field_history: list[FieldHistoryRecord] = []
    active_quote: PersistedQuoteSummary | None = None
    quotes: list[PersistedQuoteSummary] = []
    workflow_runs: list[WorkflowRunDetail] = []
    attachments: list[AttachmentSummary] = []
    outbox_messages: list[OutboxMessageSummary] = []
    customer_id: uuid.UUID | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    merged_into_ticket_id: uuid.UUID | None = None
    previous_enquiries: list[dict[str, Any]] = []
    reminders: list[dict[str, Any]] = []
    merged_sources: list[dict[str, Any]] = []
    created_at: datetime
    updated_at: datetime


class TicketPatchRequest(BaseModel):
    """Optimistic-locked update payload for PATCH /v1/tickets/{id}."""

    expected_revision: int = Field(ge=1)
    fields: ExtractedEnquiryFields | None = None
    correction_reason: str | None = Field(default=None, max_length=500)
    stage: TicketStage | None = None
    next_action: str | None = Field(default=None, max_length=300)
    owner_id: uuid.UUID | None = None
    closed_outcome: ClosedOutcome | None = None
    closed_reason: str | None = Field(default=None, max_length=500)
    reopen_action: Literal["reopen", "keep_closed", "split_new"] | None = None
    merge_action: Literal["confirm", "dismiss"] | None = None


class CreateQuoteRequest(BaseModel):
    """Input payload for POST /v1/quotes."""

    ticket_id: uuid.UUID
    ticket_revision: int | None = Field(default=None, ge=1)
    discount_code: str | None = Field(default=None, max_length=40)


class ApproveQuoteRequest(BaseModel):
    """Input payload for POST /v1/quotes/{id}/approve."""

    quote_revision: int = Field(ge=1)
    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=500)
    recipient: str | None = Field(default=None, max_length=255)
    attachments_hash: str | None = Field(default=None, max_length=64)
    terms_summary: str | None = Field(default=None, max_length=500)
    idempotency_key: str | None = Field(default=None, max_length=120)


class SendQuoteRequest(BaseModel):
    """Input payload for POST /v1/quotes/{id}/send (transactional outbox & simulator)."""

    quote_revision: int = Field(ge=1)
    channel: str = Field(default="simulated_email", min_length=1, max_length=40)
    recipient: str | None = Field(default=None, max_length=255)
    idempotency_key: str | None = Field(default=None, max_length=120)
    simulate_timeout: bool = False
