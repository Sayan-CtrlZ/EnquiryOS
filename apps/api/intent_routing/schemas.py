"""Pydantic v2 contracts for Module 10 intent routing datasets, experiments, and telemetry."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

IntentLabel = Literal[
    "product_enquiry",
    "quotation",
    "order_tracking",
    "complaint",
    "refund",
    "technical_support",
    "payment",
    "general_question",
    "spam",
    "unknown",
]

ModelCandidateId = Literal[
    "tfidf_logreg",
    "hosted_llm_baseline",
    "compact_encoder_fp32",
    "compact_encoder_int8",
    "slm_lora_optional",
]

WorkflowRouteTarget = Literal[
    "product_spec_lookup",
    "quotation_workflow",
    "order_status_lookup",
    "escalate_qa_staff",
    "escalate_refund_approver",
    "tech_prepress_queue",
    "finance_reconciliation",
    "policy_faq_rag",
    "quarantine_spam",
    "escalate_ambiguous_staff",
]


class ClassScoreRow(BaseModel):
    label: IntentLabel
    precision: float = Field(..., ge=0.0, le=1.0)
    recall: float = Field(..., ge=0.0, le=1.0)
    f1: float = Field(..., ge=0.0, le=1.0)
    support: int = Field(..., ge=0)


class LearningCurvePoint(BaseModel):
    epoch: int = Field(..., ge=1)
    train_loss: float = Field(..., ge=0.0)
    val_loss: float = Field(..., ge=0.0)
    val_macro_f1: float = Field(..., ge=0.0, le=1.0)


class QuantizationBenchmarkRow(BaseModel):
    variant: Literal["fp32", "dynamic_int8"]
    model_size_mb: float = Field(..., ge=0.0)
    warmup_ms: float = Field(..., ge=0.0)
    throughput_rps: float = Field(..., ge=0.0)
    p50_latency_ms: float = Field(..., ge=0.0)
    p95_latency_ms: float = Field(..., ge=0.0)
    test_macro_f1: float = Field(..., ge=0.0, le=1.0)
    peak_memory_mb: float = Field(..., ge=0.0)


class ModelComparisonRow(BaseModel):
    model_id: ModelCandidateId
    display_name: str
    macro_f1: float = Field(..., ge=0.0, le=1.0)
    weighted_f1: float = Field(..., ge=0.0, le=1.0)
    worst_class: IntentLabel
    worst_class_f1: float = Field(..., ge=0.0, le=1.0)
    hinglish_accuracy: float = Field(..., ge=0.0, le=1.0)
    mixed_language_errors: int = Field(..., ge=0)
    per_class_f1: dict[str, float] = Field(default_factory=dict)
    per_class_metrics: list[ClassScoreRow] = Field(default_factory=list)
    confusion_matrix: list[list[int]] = Field(default_factory=list)
    warmup_ms: float = Field(..., ge=0.0)
    warmed_p50_latency_ms: float = Field(..., ge=0.0)
    warmed_p95_latency_ms: float = Field(..., ge=0.0)
    fallback_rate: float = Field(..., ge=0.0, le=1.0)
    routed_macro_f1: float = Field(..., ge=0.0, le=1.0)
    end_to_end_p95_ms: float = Field(..., ge=0.0)
    estimated_cost_per_1k_usd: str
    checkpoint_path: str | None = None
    notes: str | None = None


class RoutingPolicySummary(BaseModel):
    tuned_on_split: Literal["val"] = "val"
    frozen_threshold: float = Field(..., ge=0.0, le=1.0)
    always_escalate_labels: list[IntentLabel]
    candidate_evaluated_on_test: ModelCandidateId
    selected_model: ModelCandidateId
    decision: Literal[
        "adopt_compact_router",
        "retain_baseline_negative_result",
        "retain_hosted_llm_negative_result",
    ]
    negative_result: bool
    decision_rationale: str
    net_cost_savings_pct_vs_hosted: float
    net_latency_reduction_pct_vs_hosted: float


class IntentExperimentRequest(BaseModel):
    seed: int = Field(default=42, ge=1, le=999999)
    train_compact_encoder: bool = True
    run_quantization_benchmark: bool = True
    run_lora_study: bool = True
    encoder_epochs: int = Field(default=8, ge=1, le=20)
    hosted_provider: Literal["mock", "groq"] = "mock"
    force_negative_threshold: float | None = Field(default=None, ge=0.5, le=0.999)


class IntentExperimentSummary(BaseModel):
    id: str
    dataset_name: str
    dataset_version: str
    seed: int
    device: str
    frozen_threshold: float
    selected_model: ModelCandidateId
    negative_result: bool
    decision: str
    created_at: datetime


class IntentExperimentDetail(IntentExperimentSummary):
    dataset_hashes: dict[str, str] = Field(default_factory=dict)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    comparisons: list[ModelComparisonRow] = Field(default_factory=list)
    learning_curves: list[LearningCurvePoint] = Field(default_factory=list)
    quantization_benchmark: list[QuantizationBenchmarkRow] = Field(default_factory=list)
    routing_policy: RoutingPolicySummary
    lora_study_summary: dict[str, Any] = Field(default_factory=dict)
    error_analysis_samples: list[dict[str, str]] = Field(default_factory=list)


class IntentClassifyRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)
    experiment_run_id: str | None = None
    ticket_id: uuid.UUID | None = None


class IntentClassifyResponse(BaseModel):
    predicted_intent: IntentLabel
    confidence: float = Field(..., ge=0.0, le=1.0)
    routed_tier: str
    escalated: bool
    escalation_reason: str | None = None
    workflow_route: WorkflowRouteTarget
    latency_ms: float = Field(..., ge=0.0)
    estimated_cost_usd: str
    commercial_authority: Literal["route_only"] = "route_only"


class IntentDatasetManifestResponse(BaseModel):
    dataset_name: str
    dataset_version: str
    total_examples: int
    split_counts: dict[str, int]
    labels: list[IntentLabel]
    sensitive_escalation_labels: list[IntentLabel]
    reviewed_samples_per_class: int
    module09_isolation_verified: bool
    split_leakage_verified: bool
    file_hashes: dict[str, str]
    class_definitions: dict[str, Any]
