"""Module 09 REST API routes for evaluations, ablations, ops metrics, and release gates."""

from fastapi import APIRouter, HTTPException, Query, status

from apps.api.auth.context import require_roles
from apps.api.auth.dependencies import CorrelationId, CurrentPrincipal, DbSession, RuntimeSettings
from apps.api.evals.dataset import get_dataset_manifest
from apps.api.evals.runner import EvalService
from apps.api.evals.schemas import (
    DatasetManifestResponse,
    EvalRunDetail,
    EvalRunRequest,
    EvalRunSummary,
    HumanReviewSubmitRequest,
)

router = APIRouter(prefix="/v1/evals", tags=["evals"])


@router.get("/dataset-info", response_model=DatasetManifestResponse)
def get_eval_dataset_info(
    principal: CurrentPrincipal,
) -> DatasetManifestResponse:
    """Return active evaluation dataset split counts and SHA-256 fixture hashes."""
    _ = principal
    return get_dataset_manifest()


@router.get("", response_model=list[EvalRunSummary])
def list_eval_runs(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[EvalRunSummary]:
    """List tenant-scoped Module 09 evaluation runs newest-first."""
    return EvalService(settings).list_runs(db, principal=principal, limit=limit)


@router.post("", response_model=EvalRunDetail, status_code=status.HTTP_201_CREATED)
def trigger_eval_run(
    payload: EvalRunRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> EvalRunDetail:
    """Run deterministic Module 09 evaluation suite, ablations & release gates."""
    return EvalService(settings).run_evaluation(
        db,
        principal=principal,
        req=payload,
        correlation_id=correlation_id,
    )


@router.get("/{run_id}", response_model=EvalRunDetail)
def get_eval_run_detail(
    run_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> EvalRunDetail:
    """Inspect a single tenant-scoped evaluation run, ablations & redacted failures."""
    detail = EvalService(settings).get_run(db, principal=principal, run_id=run_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Eval run not found.")
    return detail


@router.post("/{run_id}/review", response_model=EvalRunDetail)
def submit_eval_human_review(
    run_id: str,
    payload: HumanReviewSubmitRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> EvalRunDetail:
    """Record human adjudication or release sign-off (approver or admin role required)."""
    require_roles(principal, {"approver", "admin"})
    try:
        updated = EvalService(settings).submit_human_review(
            db,
            principal=principal,
            run_id=run_id,
            req=payload,
            correlation_id=correlation_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Eval run not found.")
    return updated
