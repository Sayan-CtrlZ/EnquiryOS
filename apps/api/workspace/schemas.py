"""Pydantic v2 schemas for Module 07 daily workspace, reminders, customers & catalog import."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from apps.api.enquiries.ticket_schemas import TicketStage
from apps.api.quotes.schemas import DecimalStr

QueueBucket = Literal["new", "waiting", "overdue", "awaiting_approval", "closed"]
ReminderStatus = Literal["scheduled", "paused", "cancelled", "ready_for_review", "dismissed"]


class OverviewCounts(BaseModel):
    """Queue counts displayed on the daily Overview screen."""

    new: int = 0
    waiting: int = 0
    overdue: int = 0
    awaiting_approval: int = 0
    closed: int = 0
    total: int = 0


class AssigneeOption(BaseModel):
    """Active staff member option for assignee filters."""

    id: uuid.UUID
    full_name: str
    role: str


class OverviewTicketRow(BaseModel):
    """Enriched ticket item shown across Overview and Enquiry Pipeline views."""

    id: uuid.UUID
    stage: TicketStage
    queue_bucket: QueueBucket
    owner_id: uuid.UUID | None = None
    owner_name: str | None = None
    customer_id: uuid.UUID | None = None
    customer_name: str | None = None
    channel: str | None = None
    thread_reference: str | None = None
    product: str | None = None
    requested_total_units: int | None = None
    next_action: str
    due_date: date | None = None
    is_overdue: bool = False
    overdue_reason: str | None = None
    age_hours: int = 0
    revision: int
    active_quote_subtotal: DecimalStr | None = None
    active_quote_currency: str | None = None
    active_reminder_count: int = 0
    next_reminder_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class OverviewDashboardResponse(BaseModel):
    """Overview metrics, filterable queue rows, and assignee list."""

    counts: OverviewCounts
    items: list[OverviewTicketRow]
    assignees: list[AssigneeOption]
    channels: list[str]
    as_of: datetime


class ScheduleReminderRequest(BaseModel):
    """Input to schedule a business-calendar follow-up reminder (never auto-sent in pilot)."""

    quote_id: uuid.UUID | None = None
    business_days: int | None = Field(default=None, ge=1, le=30)
    reference_time: datetime | None = None
    custom_note: str | None = Field(default=None, max_length=500)


class ReminderRecord(BaseModel):
    """Follow-up reminder record returned on tickets and overview."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    quote_id: uuid.UUID | None = None
    status: ReminderStatus
    due_at: datetime
    business_days_delay: int
    suggested_reply: str
    cancel_reason: str | None = None
    cancelled_at: datetime | None = None
    buyer_opted_out: bool = False
    created_at: datetime


class CustomerEnquiryLink(BaseModel):
    """Related or prior enquiry belonging to the same customer."""

    id: uuid.UUID
    stage: TicketStage
    product: str | None = None
    requested_total_units: int | None = None
    due_date: date | None = None
    merged_into_ticket_id: uuid.UUID | None = None
    updated_at: datetime


class CustomerDetailResponse(BaseModel):
    """Verified buyer identity + previous/linked enquiries."""

    id: uuid.UUID
    channel: str
    external_id: str
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None
    created_at: datetime
    enquiries: list[CustomerEnquiryLink] = []


class MergedSourceSummary(BaseModel):
    """Provenance record allowing an authorized rep to undo a mistaken merge."""

    source_ticket_id: uuid.UUID
    message_count: int
    attachment_count: int
    closed_reason: str | None = None
    updated_at: datetime


class UnmergeRequest(BaseModel):
    """Optional source ticket selector when undoing a cross-channel merge."""

    source_ticket_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=300)


class CatalogRateHistoryEntry(BaseModel):
    """Historical or active approved rate version with quantity tiers."""

    id: uuid.UUID
    unit_rate: DecimalStr
    currency: str
    min_qty: int
    max_qty: int | None = None
    rate_version: str
    effective_from: datetime
    effective_to: datetime | None = None
    is_approved: bool


class CatalogVariantOverview(BaseModel):
    """Variant stock snapshot and rate history."""

    variant_id: uuid.UUID
    size: str
    available_units: int
    warehouse: str | None = None
    stock_checked_at: datetime | None = None
    current_rate: DecimalStr | None = None
    currency: str | None = None
    current_rate_version: str | None = None
    rate_history: list[CatalogRateHistoryEntry] = []


class CatalogProductOverview(BaseModel):
    """Product group displayed in Products & Quotes."""

    product_id: uuid.UUID
    sku: str
    product_name: str
    colour: str
    material: str
    gsm: int
    variants: list[CatalogVariantOverview] = []


class AuthorizedDiscountRule(BaseModel):
    """Configured volume discount rule."""

    code: str
    min_qty: int
    discount_pct: str


class CatalogOverviewResponse(BaseModel):
    """Complete tenant catalog, stock timestamps, rate history & quantity break rules."""

    products: list[CatalogProductOverview]
    discount_rules: list[AuthorizedDiscountRule]


class CsvImportPreviewRequest(BaseModel):
    """Raw CSV content submitted for pre-commit validation preview."""

    csv_content: str = Field(min_length=1, max_length=500000)


class CsvImportPreviewRow(BaseModel):
    """Per-row validation outcome before committing CSV import."""

    row_number: int
    valid: bool
    errors: list[str] = []
    sku: str = ""
    product_name: str = ""
    colour: str = ""
    material: str = ""
    gsm: int | None = None
    size: str = ""
    available_units: int | None = None
    unit_rate: DecimalStr | None = None
    currency: str = "USD"
    min_qty: int = 1
    max_qty: int | None = None
    rate_version: str = ""
    warehouse: str = "Main Warehouse"


class CsvImportPreviewResponse(BaseModel):
    """Structured CSV import preview summary."""

    total_rows: int
    valid_count: int
    error_count: int
    can_commit: bool
    rows: list[CsvImportPreviewRow]


class CsvImportCommitResponse(BaseModel):
    """Result after committing validated CSV catalog rows."""

    imported_rows: int
    products_upserted: int
    variants_upserted: int
    rates_created: int
