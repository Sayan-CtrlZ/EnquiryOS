"""Typed schemas for Module 05 validated commercial tools, workflows, and approvals."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from apps.api.quotes.schemas import DecimalStr

WorkflowIntent = Literal["quote_request", "policy_question", "complaint", "clarification"]


class StockVariantAvailability(BaseModel):
    """Read-only stock availability per SKU size."""

    sku: str
    size: str
    requested_units: int
    available_units: int
    shortfall_units: int
    warehouse: str
    checked_at: datetime


class StockAlternativeSuggestion(BaseModel):
    """Alternative in-stock size or variant suggested when stock is insufficient."""

    sku: str
    size: str
    available_units: int
    warehouse: str


class StockLookupResult(BaseModel):
    """Result returned by check_stock tool."""

    sku: str
    has_shortfall: bool
    variants: list[StockVariantAvailability] = []
    alternatives: list[StockAlternativeSuggestion] = []


class RateTierQuote(BaseModel):
    """Validated rate tier resolved from rate_versions."""

    rate_id: uuid.UUID
    sku: str
    size: str
    unit_rate: DecimalStr
    currency: str
    min_qty: int
    max_qty: int | None
    rate_version: str
    effective_from: datetime
    effective_to: datetime | None = None


class RateLookupResult(BaseModel):
    """Result returned by get_rate tool."""

    sku: str
    currency: str
    total_units: int
    discount_code: str | None = None
    discount_rate: Decimal = Decimal("0.00")
    rates_by_size: dict[str, RateTierQuote]


class CalculatedLine(BaseModel):
    """Decimal line calculation output."""

    sku: str
    size: str
    quantity: int
    available_units: int
    shortfall_units: int
    unit_rate: DecimalStr
    line_total: DecimalStr
    currency: str
    rate_version: str


class QuoteCalculationResult(BaseModel):
    """Result returned by calculate_quote separating goods, discounts, freight & tax."""

    sku: str
    currency: str
    goods_subtotal: DecimalStr
    discount_total: DecimalStr
    net_goods_total: DecimalStr
    freight_status: str = "Pending — excluded from goods subtotal"
    tax_status: str = "Pending — excluded from goods subtotal"
    delivery_status: str = "Unconfirmed — subject to operations approval"
    stock_checked_at: datetime
    has_stock_shortfall: bool
    alternatives: list[StockAlternativeSuggestion] = []
    lines: list[CalculatedLine] = []


class ApprovalRecordSummary(BaseModel):
    """Persisted approval/block/send audit record."""

    id: uuid.UUID
    quote_id: uuid.UUID
    quote_revision: int
    actor_user_id: uuid.UUID | None = None
    actor_role: str
    decision: str
    reason: str | None = None
    snapshot_hash: str
    recipient: str | None = None
    total_amount: DecimalStr
    currency: str
    created_at: datetime


class ToolCallSummary(BaseModel):
    """Persisted tool execution telemetry entry."""

    id: uuid.UUID
    tool_name: str
    redacted_args: dict[str, Any] | None = None
    outcome: str
    error_code: str | None = None
    duration_ms: int
    created_at: datetime


class CheckpointSummary(BaseModel):
    """Persisted workflow checkpoint entry."""

    id: uuid.UUID
    ticket_id: uuid.UUID | None = None
    node_name: str
    checkpoint_phase: str = "node_complete"
    step_index: int
    idempotency_key: str | None = None
    state_json: dict[str, Any]
    created_at: datetime


class WorkflowRunDetail(BaseModel):
    """Full LangGraph workflow trace returned by /v1/workflows."""

    id: str
    ticket_id: uuid.UUID
    ticket_revision: int = 1
    message_id: uuid.UUID | None = None
    correlation_id: str | None = None
    intent: str
    status: str
    current_node: str
    tool_call_count: int
    max_tool_calls: int
    error_count: int = 0
    pending_approval: bool = False
    quote_id: uuid.UUID | None = None
    pending_outbox_id: uuid.UUID | None = None
    resumed_from_checkpoint_id: uuid.UUID | None = None
    latency_ms: int
    manual_task_reason: str | None = None
    open_questions: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    tool_results: dict[str, Any] = Field(default_factory=dict)
    state_snapshot: dict[str, Any] = Field(default_factory=dict)
    redis_progress: dict[str, Any] | None = None
    tool_calls: list[ToolCallSummary] = []
    checkpoints: list[CheckpointSummary] = []
    created_at: datetime
    updated_at: datetime
