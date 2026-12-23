"""Pydantic v2 contracts for Module 11 load benchmarks, optimizations, jobs & drills."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class LatencyPercentiles(BaseModel):
    p50: float = Field(..., ge=0.0)
    p95: float = Field(..., ge=0.0)
    p99: float = Field(..., ge=0.0)


class StagedLoadTierResult(BaseModel):
    concurrency: int = Field(..., ge=1)
    events_total: int = Field(..., ge=1)
    events_per_org: dict[str, int] = Field(default_factory=dict)
    workload_mix_counts: dict[str, int] = Field(default_factory=dict)
    ack_latency_ms: LatencyPercentiles
    first_output_latency_ms: LatencyPercentiles
    completion_latency_ms: LatencyPercentiles
    queue_wait_p95_ms: float = Field(..., ge=0.0)
    throughput_rps: float = Field(..., ge=0.0)
    error_rate: float = Field(..., ge=0.0, le=1.0)
    cpu_percent: float = Field(..., ge=0.0)
    rss_memory_mb: float = Field(..., ge=0.0)
    estimated_cost_per_1k_usd: str


class OptimizationComparisonRow(BaseModel):
    variant: Literal["unoptimized_sequential", "optimized_parallel_cached"]
    total_requests: int = Field(..., ge=1)
    p50_ms: float = Field(..., ge=0.0)
    p95_ms: float = Field(..., ge=0.0)
    p99_ms: float = Field(..., ge=0.0)
    throughput_rps: float = Field(..., ge=0.0)
    embedding_cache_hits: int = Field(..., ge=0)
    embedding_cache_misses: int = Field(..., ge=0)
    embedding_calls_executed: int = Field(..., ge=0)
    stock_cache_bypassed_for_approval: bool
    pool_status: dict[str, Any] = Field(default_factory=dict)


class FailureDrillScenarioResult(BaseModel):
    scenario: Literal[
        "crash_after_quote_replay",
        "transient_429_recovery",
        "persistent_s3_quarantine",
        "outbox_timeout_reconcile",
        "org_quota_backpressure",
    ]
    passed: bool
    attempts_recorded: int = Field(..., ge=0)
    total_backoff_ms: int = Field(..., ge=0)
    final_job_status: str
    duplicate_tickets_created: int = Field(..., ge=0)
    duplicate_outbox_sends: int = Field(..., ge=0)
    detail: str


class ScaleIndexBenchmarkResult(BaseModel):
    seeded_sections: int = Field(..., ge=1)
    batches_inserted: int = Field(..., ge=1)
    modified_sections: int = Field(..., ge=0)
    changed_chunk_rows: int = Field(..., ge=0)
    reused_chunk_rows: int = Field(..., ge=0)
    embedding_calls_executed: int = Field(..., ge=0)
    query_p50_ms: float = Field(..., ge=0.0)
    query_p95_ms: float = Field(..., ge=0.0)
    estimated_index_size_mb: float = Field(..., ge=0.0)
    scale_note: str


class JobStatusRecord(BaseModel):
    id: uuid.UUID
    job_id: str
    ticket_id: uuid.UUID | None = None
    correlation_id: str | None = None
    queue_name: str
    task_name: str
    idempotency_key: str
    status: str
    attempt_count: int
    max_attempts: int
    last_backoff_ms: int
    failure_reason: str | None = None
    ack_at: datetime
    first_output_at: datetime | None = None
    completed_at: datetime | None = None


class ScalabilitySuiteRequest(BaseModel):
    concurrencies: list[int] = Field(
        default_factory=lambda: [1, 10, 50], min_length=1, max_length=5
    )
    events_per_tier: int = Field(default=20, ge=10, le=500)
    run_optimization_ab: bool = True
    run_failure_drills: bool = True
    run_index_scale_probe: bool = True
    index_seed_sections: int = Field(default=250, ge=50, le=10000)


class ScalabilitySuiteSummary(BaseModel):
    id: str
    run_type: str
    hardware: str
    provider_mode: str
    total_events: int
    failed_events: int
    duplicate_sends: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    created_at: datetime


class ScalabilitySuiteDetail(ScalabilitySuiteSummary):
    staged_load: list[StagedLoadTierResult] = Field(default_factory=list)
    optimization_ab: list[OptimizationComparisonRow] = Field(default_factory=list)
    failure_drills: list[FailureDrillScenarioResult] = Field(default_factory=list)
    index_scale: ScaleIndexBenchmarkResult | None = None
    pool_status: dict[str, Any] = Field(default_factory=dict)
    worker_queues: dict[str, str] = Field(default_factory=dict)
