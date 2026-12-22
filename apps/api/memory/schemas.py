"""Pydantic v2 schemas for Module 08 tiered memory, budget packing, and workflow recovery."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

PreferenceStatus = Literal["confirmed", "pending", "superseded", "deleted"]


class TokenBudgetAllocation(BaseModel):
    """Strict 4,000-token input prompt allocation and savings comparison."""

    instructions_limit: int = 700
    state_limit: int = 800
    messages_limit: int = 1000
    evidence_limit: int = 1500
    total_limit: int = 4000
    instructions_used: int = 0
    state_used: int = 0
    messages_used: int = 0
    evidence_used: int = 0
    total_used: int = 0
    full_history_tokens: int = 0
    tokens_saved: int = 0
    reduction_pct: float = 0.0
    critical_constraints_preserved: bool = True
    truncated_sections: list[str] = Field(default_factory=list)


class SupersededFactRecord(BaseModel):
    """Tracks an older statement explicitly superseded by a newer correction."""

    field_name: str
    old_value: Any = None
    new_value: Any = None
    source_message_id: str | None = None
    revision: int | None = None
    reason: str | None = None


class CustomerPreferenceRecord(BaseModel):
    """Remembered customer preference scoped to organisation_id and customer_id."""

    id: uuid.UUID
    customer_id: uuid.UUID
    pref_key: str
    pref_value: str
    confirmation_status: str
    source_message_id: uuid.UUID | None = None
    revision: int
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UpsertCustomerPreferenceRequest(BaseModel):
    """Create or update a verified customer preference."""

    pref_key: str = Field(min_length=1, max_length=80)
    pref_value: str = Field(min_length=1, max_length=500)
    confirmation_status: Literal["confirmed", "pending"] = "confirmed"
    source_message_id: uuid.UUID | None = None


class UpdateCustomerPreferenceRequest(BaseModel):
    """Edit or revise an existing remembered customer preference."""

    pref_value: str = Field(min_length=1, max_length=500)
    confirmation_status: Literal["confirmed", "pending", "superseded"] = "confirmed"


class ConversationSummaryRecord(BaseModel):
    """Rolling ticket conversation summary with source message references."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    summary_text: str
    message_count_covered: int
    first_message_id: uuid.UUID | None = None
    last_message_id: uuid.UUID | None = None
    cited_message_ids: list[str] = Field(default_factory=list)
    confirmed_facts: dict[str, Any] = Field(default_factory=dict)
    superseded_facts: list[SupersededFactRecord] = Field(default_factory=list)
    packed_input_tokens: int = 0
    full_history_tokens: int = 0
    revision: int = 1
    updated_at: datetime


class ConversationExcerptMatch(BaseModel):
    """Relevant historical message excerpt retrieved within authorized tenant & ticket scope."""

    message_id: uuid.UUID
    relevance_score: float
    excerpt: str
    created_at: datetime


class TicketMemorySnapshot(BaseModel):
    """Complete tiered memory inspection payload for a ticket."""

    ticket_id: uuid.UUID
    customer_id: uuid.UUID | None = None
    isolated_from_other_orders: bool = True
    redis_backend: Literal["redis", "memory"] = "memory"
    summary: ConversationSummaryRecord | None = None
    preferences: list[CustomerPreferenceRecord] = Field(default_factory=list)
    budget: TokenBudgetAllocation = Field(default_factory=TokenBudgetAllocation)
    relevant_excerpts: list[ConversationExcerptMatch] = Field(default_factory=list)
    filtered_irrelevant_sources: list[str] = Field(default_factory=list)
    packed_prompt_preview: dict[str, str] = Field(default_factory=dict)


class RetentionApplyRequest(BaseModel):
    """Optional retention cutoff override for testing/staff enforcement."""

    retention_days_override: int | None = Field(default=None, ge=0, le=3650)


class RetentionApplyResult(BaseModel):
    """Result after enforcing tenant conversation retention & cache cleanup."""

    ticket_id: uuid.UUID
    retention_days: int
    redacted_messages: int
    purged_cache_keys: int
    cutoff_at: datetime


class VerifierStrategyMetrics(BaseModel):
    """Measured workflow benchmark metrics for a single orchestration configuration."""

    strategy: Literal["single_workflow", "coordinator_plus_verifier"]
    cases_evaluated: int
    correct_decisions: int
    material_errors: int
    total_input_tokens: int
    total_output_tokens: int
    avg_latency_ms: float
    estimated_cost_usd: float


class VerifierBenchmarkReport(BaseModel):
    """Side-by-side comparison of single coordinator vs. separate verifier agent."""

    dataset_name: str
    cases_count: int
    provider: str
    single_workflow: VerifierStrategyMetrics
    coordinator_plus_verifier: VerifierStrategyMetrics
    recommendation: Literal["retain_single_workflow", "adopt_verifier"]
    rationale: str


class RecoverWorkflowsResponse(BaseModel):
    """Summary returned after worker crash recovery / checkpoint resume scan."""

    resumed_count: int
    skipped_already_settled: int
    duplicate_sends_prevented: int
    resumed_run_ids: list[str] = Field(default_factory=list)
