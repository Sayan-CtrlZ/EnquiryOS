"""Pydantic v2 schemas for Module 01 enquiry extraction and review."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from apps.api.quotes.schemas import QuoteDraft


def _clean_optional_str(value: str | None) -> str | None:
    """Normalize empty or whitespace-only strings to None."""
    if value is None:
        return None
    stripped = " ".join(value.strip().split())
    return stripped if stripped else None


class EvidenceSpan(BaseModel):
    """Exact substring evidence from the buyer message supporting a field."""

    field_name: str
    quote: str
    source: Literal["current_message", "prior_message"] = "current_message"


class ExtractedEnquiryFields(BaseModel):
    """Structured textile enquiry attributes extracted from buyer text."""

    product: str | None = None
    colour: str | None = None
    material: str | None = None
    gsm: int | None = Field(default=None, gt=0)
    requested_total_units: int | None = Field(default=None, gt=0)
    quantities_by_size: dict[str, int] | None = None
    printing_choice: str | None = None
    destination: str | None = None
    deadline_raw: str | None = None
    deadline_date: date | None = None
    notes: str | None = None

    @field_validator(
        "product",
        "colour",
        "material",
        "printing_choice",
        "destination",
        "deadline_raw",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_strings(cls, value: object) -> str | None:
        """Convert blank strings to None and collapse internal whitespace."""
        if value is None:
            return None
        if isinstance(value, str):
            return _clean_optional_str(value)
        raise ValueError("Expected string or null.")

    @field_validator("quantities_by_size", mode="before")
    @classmethod
    def validate_quantities_by_size(
        cls, value: object
    ) -> dict[str, int] | None:
        """Normalize size keys to uppercase and require positive integer piece counts."""
        if value is None:
            return None
        if not isinstance(value, dict):
            raise ValueError("quantities_by_size must be a mapping of size to integer units.")
        if not value:
            return None

        normalized: dict[str, int] = {}
        for raw_size, raw_qty in value.items():
            size_key = str(raw_size).strip().upper()
            if not size_key:
                raise ValueError("Size key cannot be empty.")
            if isinstance(raw_qty, bool) or not isinstance(raw_qty, int):
                raise ValueError(f"Quantity for size {size_key} must be an integer.")
            if raw_qty <= 0:
                raise ValueError(f"Quantity for size {size_key} must be greater than zero.")
            normalized[size_key] = normalized.get(size_key, 0) + raw_qty
        return normalized


class ValidationIssue(BaseModel):
    """Missing field, conflict, stock warning, or safety alert."""

    code: str
    severity: Literal["error", "warning"]
    field_name: str | None = None
    message: str


class DecisionResult(BaseModel):
    """Decision state and concise clarification question for the sales rep."""

    status: Literal["ready", "needs_clarification", "needs_review"]
    is_complete: bool
    missing_fields: list[str] = []
    issues: list[ValidationIssue] = []
    clarification_question: str | None = None
    next_step: str


class ModelUsage(BaseModel):
    """Telemetry for a single model gateway call."""

    provider: str
    model_id: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    status: Literal["success", "timeout", "rate_limited", "schema_error", "error", "skipped"]


class ProcessEnquiryRequest(BaseModel):
    """Input payload for POST /v1/prototype/process-enquiry."""

    message: str = Field(min_length=1, max_length=10000)
    prior_message: str | None = Field(default=None, max_length=10000)
    reference_time: datetime | None = None
    timezone: str | None = None
    provider: Literal["mock", "groq"] | None = None
    simulate_timeout: bool = False
    stock_overrides: dict[str, int] | None = None

    @field_validator("message")
    @classmethod
    def require_non_blank_message(cls, value: str) -> str:
        """Preserve original formatting while rejecting whitespace-only messages."""
        if not value.strip():
            raise ValueError("Message cannot be empty or whitespace only.")
        return value


class RecalculateEnquiryRequest(BaseModel):
    """Input payload for POST /v1/prototype/recalculate."""

    original_message: str = Field(min_length=1, max_length=10000)
    prior_message: str | None = Field(default=None, max_length=10000)
    fields: ExtractedEnquiryFields
    evidence: list[EvidenceSpan] = []
    reference_time: datetime | None = None
    timezone: str | None = None
    stock_overrides: dict[str, int] | None = None


class EnquiryEvaluationResponse(BaseModel):
    """Full response contract returned to the Module 01 Review Panel."""

    correlation_id: str
    original_message: str
    prior_message: str | None = None
    extraction_status: Literal["success", "timeout", "error", "manual"]
    reference_time: datetime
    timezone: str
    fields: ExtractedEnquiryFields
    evidence: list[EvidenceSpan] = []
    decision: DecisionResult
    quote: QuoteDraft
    elapsed_ms: float
    model_usage: ModelUsage
    error: str | None = None
