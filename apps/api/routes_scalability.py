"""Module 11 REST API routes for load benchmarks, jobs, quotas & Prometheus metrics."""

from __future__ import annotations

from db.models import JobExecution, OutboxMessage
from db.session import get_pool_status
from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from apps.api.auth.context import bind_postgres_tenant_context, require_roles
from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.memory.redis_store import get_redis_store
from apps.api.scalability.metrics import get_metrics_collector
from apps.api.scalability.resilience import check_org_quota
from apps.api.scalability.schemas import (
    JobStatusRecord,
    ScalabilitySuiteDetail,
    ScalabilitySuiteRequest,
    ScalabilitySuiteSummary,
)
from apps.api.scalability.service import ScalabilityService

router = APIRouter(prefix="/v1/scalability", tags=["scalability"])
metrics_router = APIRouter(tags=["observability"])


class QuotaProbeRequest(BaseModel):
    rpm_limit: int | None = Field(default=None, ge=1, le=100000)
    max_pending_jobs: int | None = Field(default=None, ge=1, le=100000)


class QuotaProbeResponse(BaseModel):
    allowed: bool
    requests_in_window: int
    rpm_limit: int
    pending_jobs: int
    max_pending_jobs: int
    retry_after_seconds: int
    reason: str | None = None


@router.get("/runs", response_model=list[ScalabilitySuiteSummary])
def list_scalability_runs(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[ScalabilitySuiteSummary]:
    """List tenant-scoped Module 11 load & resilience benchmark runs newest-first."""
    return ScalabilityService(settings).list_runs(db, principal=principal, limit=limit)


@router.post(
    "/runs",
    response_model=ScalabilitySuiteDetail,
    status_code=status.HTTP_201_CREATED,
)
def run_scalability_suite(
    payload: ScalabilitySuiteRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> ScalabilitySuiteDetail:
    """Execute staged 1/10/50 concurrency load tests, optimization A/B & failure drills."""
    require_roles(principal, {"approver", "admin"})
    return ScalabilityService(settings).run_scalability_suite(
        db,
        principal=principal,
        req=payload,
        correlation_id=correlation_id,
    )


@router.get("/runs/{run_id}", response_model=ScalabilitySuiteDetail)
def get_scalability_run_detail(
    run_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> ScalabilitySuiteDetail:
    """Fetch complete staged concurrency, optimization A/B, failure drill & index report."""
    detail = ScalabilityService(settings).get_run(db, principal=principal, run_id=run_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scalability run not found.",
        )
    return detail


@router.get("/jobs", response_model=list[JobStatusRecord])
def list_scalability_jobs(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[JobStatusRecord]:
    """Locate persisted async jobs (`completed`, `pending`, `failed`, `dlq`, etc.)."""
    return ScalabilityService(settings).list_jobs(
        db,
        principal=principal,
        status_filter=status_filter,
        limit=limit,
    )


@router.get("/jobs/{job_id}", response_model=JobStatusRecord)
def get_scalability_job(
    job_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> JobStatusRecord:
    """Locate a single acknowledged job by job_id within the caller's organisation."""
    job = ScalabilityService(settings).get_job_by_id(db, principal=principal, job_id=job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job execution record not found.",
        )
    return job


@router.post("/quota-probe", response_model=QuotaProbeResponse)
def probe_org_quota(
    payload: QuotaProbeRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> QuotaProbeResponse | JSONResponse:
    """Evaluate per-organisation rate limit and worker queue backpressure."""
    redis_store = get_redis_store(settings)
    res = check_org_quota(
        db,
        redis_store,
        organisation_id=principal.organisation_id,
        rpm_limit=payload.rpm_limit or settings.org_rate_limit_rpm,
        max_pending_jobs=payload.max_pending_jobs or settings.org_max_pending_jobs,
    )
    if not res.allowed:
        get_metrics_collector().inc_quota_rejection()
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": str(res.retry_after_seconds)},
            content={
                "error": {
                    "code": "RATE_LIMIT_OR_BACKPRESSURE",
                    "message": res.reason or "Organisation quota exceeded.",
                    "correlation_id": correlation_id,
                    "details": {
                        "requests_in_window": res.requests_in_window,
                        "rpm_limit": res.rpm_limit,
                        "pending_jobs": res.pending_jobs,
                        "max_pending_jobs": res.max_pending_jobs,
                        "retry_after_seconds": res.retry_after_seconds,
                    },
                }
            },
        )
    return QuotaProbeResponse(
        allowed=res.allowed,
        requests_in_window=res.requests_in_window,
        rpm_limit=res.rpm_limit,
        pending_jobs=res.pending_jobs,
        max_pending_jobs=res.max_pending_jobs,
        retry_after_seconds=res.retry_after_seconds,
        reason=res.reason,
    )


@metrics_router.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> PlainTextResponse:
    """Expose tenant-scoped Prometheus 0.0.4 operational metrics."""
    bind_postgres_tenant_context(db, principal.organisation_id)
    job_rows = db.execute(
        select(JobExecution.status, func.count(JobExecution.id))
        .where(JobExecution.organisation_id == principal.organisation_id)
        .group_by(JobExecution.status)
    ).all()
    job_counts = {st: cnt for st, cnt in job_rows}

    outbox_rows = db.execute(
        select(OutboxMessage.status, func.count(OutboxMessage.id))
        .where(OutboxMessage.organisation_id == principal.organisation_id)
        .group_by(OutboxMessage.status)
    ).all()
    outbox_counts = {st: cnt for st, cnt in outbox_rows}

    pool_status = get_pool_status(db.get_bind())
    cache_backend = get_redis_store(settings).backend_name
    text = get_metrics_collector().render_prometheus_text(
        db_pool_status=pool_status,
        job_status_counts=job_counts,
        outbox_status_counts=outbox_counts,
        cache_backend=cache_backend,
    )
    return PlainTextResponse(content=text, media_type="text/plain; version=0.0.4")
