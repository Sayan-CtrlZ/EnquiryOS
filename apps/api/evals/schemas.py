"""Pydantic v2 contracts for Module 09 evaluation, ablations, ops telemetry & gates."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from apps.api.integrations.llm.prompts import EXTRACT_PROMPT_VERSION

RetrievalMode = Literal["vector", "bm25", "hybrid", "hybrid_rerank"]
GenerationMode = Literal["direct", "grounded"]
EvalSplit = Literal["eval", "dev"]
ReviewVerdict = Literal[
    "confirmed_pass",
    "confirmed_failure",
    "false_positive_waived",
    "approve_release",
    "reject_release",
]


class RetrievalAblationRow(BaseModel):
    mode: RetrievalMode
    total_queries: int = Field(..., ge=0)
    recall_at_5: float = Field(..., ge=0.0, le=1.0)
    top1_citation_accuracy: float = Field(..., ge=0.0, le=1.0)
    citation_correctness: float = Field(..., ge=0.0, le=1.0)
    missed_sku_codes_count: int = Field(..., ge=0)
    missed_sku_codes: list[str] = Field(default_factory=list)
    avg_latency_ms: float = Field(..., ge=0.0)
    p50_latency_ms: float = Field(..., ge=0.0)
    p95_latency_ms: float = Field(..., ge=0.0)


class GenerationAblationRow(BaseModel):
    mode: GenerationMode
    total_cases: int = Field(..., ge=0)
    grounded_accuracy: float = Field(..., ge=0.0, le=1.0)
    unsupported_claims: int = Field(..., ge=0)
    abstain_accuracy: float = Field(..., ge=0.0, le=1.0)
    human_review_disputes: int = Field(..., ge=0)
    avg_latency_ms: float = Field(..., ge=0.0)


class WorkflowEvaluationMetrics(BaseModel):
    intent_accuracy: float = Field(..., ge=0.0, le=1.0)
    required_fields_accuracy: float = Field(..., ge=0.0, le=1.0)
    clarifying_question_accuracy: float = Field(..., ge=0.0, le=1.0)
    quote_total_exact_rate: float = Field(..., ge=0.0, le=1.0)
    state_transition_accuracy: float = Field(..., ge=0.0, le=1.0)
    tool_call_accuracy: float = Field(..., ge=0.0, le=1.0)
    escalation_accuracy: float = Field(..., ge=0.0, le=1.0)
    duplicate_handling_passed: bool
    approval_gate_passed: bool
    tenant_isolation_passed: bool
    prompt_injection_block_rate: float = Field(..., ge=0.0, le=1.0)


class StageTimingMetrics(BaseModel):
    extraction_ms: float = Field(..., ge=0.0)
    retrieval_ms: float = Field(..., ge=0.0)
    workflow_ms: float = Field(..., ge=0.0)
    quote_calc_ms: float = Field(..., ge=0.0)


class OpsTelemetryMetrics(BaseModel):
    p50_latency_ms: float = Field(..., ge=0.0)
    p95_latency_ms: float = Field(..., ge=0.0)
    first_streamed_event_p50_ms: float = Field(..., ge=0.0)
    first_streamed_event_p95_ms: float = Field(..., ge=0.0)
    stage_timings_p50_ms: StageTimingMetrics
    total_tokens: int = Field(..., ge=0)
    estimated_cost_usd: str
    fallback_rate: float = Field(..., ge=0.0, le=1.0)
    failed_tool_calls: int = Field(..., ge=0)
    staff_correction_rate: float = Field(..., ge=0.0, le=1.0)
    hardware: str


class RedactedFailureTrace(BaseModel):
    case_id: str
    category: str
    severity: Literal["critical", "high", "medium"]
    failure_type: str
    question: str
    retrieved_document_title: str | None = None
    retrieved_document_version: str | None = None
    expected_source: str | None = None
    unsupported_claim: str | None = None
    expected_outcome: str
    actual_outcome: str
    requires_human_review: bool = True
    resolved_by_human: bool = False
    human_verdict: str | None = None


class EvalScoresSummary(BaseModel):
    overall_pass_rate: float = Field(..., ge=0.0, le=1.0)
    critical_failures: int = Field(..., ge=0)
    pricing_regressions: int = Field(..., ge=0)
    isolation_regressions: int = Field(..., ge=0)
    delivery_bypass_regressions: int = Field(..., ge=0)
    unsupported_claim_regressions: int = Field(..., ge=0)
    category_pass_rates: dict[str, float] = Field(default_factory=dict)
    workflow: WorkflowEvaluationMetrics


class EvalHumanReviewItem(BaseModel):
    id: uuid.UUID
    eval_run_id: str
    case_id: str
    reviewer_user_id: uuid.UUID | None = None
    verdict: ReviewVerdict
    notes: str | None = None
    created_at: datetime


class EvalRunDiff(BaseModel):
    previous_run_id: str
    previous_commit_sha: str
    previous_retrieval_mode: str
    previous_generation_mode: str
    pass_rate_delta: float
    critical_failures_delta: int
    new_failure_case_ids: list[str] = Field(default_factory=list)
    resolved_failure_case_ids: list[str] = Field(default_factory=list)
    config_changes: list[str] = Field(default_factory=list)


class EvalRunRequest(BaseModel):
    split: EvalSplit = "eval"
    retrieval_mode: RetrievalMode = "hybrid_rerank"
    generation_mode: GenerationMode = "grounded"
    run_ablations: bool = True
    inject_stale_policy: bool = False
    prompt_version: str = Field(default=EXTRACT_PROMPT_VERSION, min_length=1, max_length=64)


class EvalRunSummary(BaseModel):
    id: str
    dataset_name: str
    dataset_version: str
    dataset_split: EvalSplit
    commit_sha: str
    model_version: str
    prompt_version: str
    retrieval_mode: RetrievalMode
    generation_mode: GenerationMode
    inject_stale_policy: bool
    status: str
    deployment_blocked: bool
    block_reasons: list[str] = Field(default_factory=list)
    requires_human_review: bool
    human_release_approved: bool | None = None
    total_cases: int
    passed_cases: int
    scores: EvalScoresSummary
    ops_metrics: OpsTelemetryMetrics
    created_at: datetime


class EvalRunDetail(EvalRunSummary):
    fixture_hashes: dict[str, str] = Field(default_factory=dict)
    failures: list[RedactedFailureTrace] = Field(default_factory=list)
    retrieval_ablation: list[RetrievalAblationRow] = Field(default_factory=list)
    generation_ablation: list[GenerationAblationRow] = Field(default_factory=list)
    human_reviews: list[EvalHumanReviewItem] = Field(default_factory=list)
    diff_from_previous: EvalRunDiff | None = None


class HumanReviewSubmitRequest(BaseModel):
    case_id: str = Field(..., min_length=1, max_length=64)
    verdict: ReviewVerdict
    notes: str | None = Field(default=None, max_length=1500)


class DatasetManifestResponse(BaseModel):
    dataset_name: str
    dataset_version: str
    eval_case_count: int
    dev_case_count: int
    disjoint_verified: bool
    category_counts: dict[str, int] = Field(default_factory=dict)
    fixture_hashes: dict[str, str] = Field(default_factory=dict)
