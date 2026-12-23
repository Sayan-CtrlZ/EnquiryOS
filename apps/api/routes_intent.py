"""Module 10 REST API routes for intent dataset, training comparisons & confidence routing."""

from fastapi import APIRouter, HTTPException, Query, status

from apps.api.auth.context import require_roles
from apps.api.auth.dependencies import CorrelationId, CurrentPrincipal, DbSession, RuntimeSettings
from apps.api.intent_routing.dataset import get_intent_dataset_manifest
from apps.api.intent_routing.schemas import (
    IntentClassifyRequest,
    IntentClassifyResponse,
    IntentDatasetManifestResponse,
    IntentExperimentDetail,
    IntentExperimentRequest,
    IntentExperimentSummary,
)
from apps.api.intent_routing.service import IntentRoutingService

router = APIRouter(prefix="/v1/intent-routing", tags=["intent-routing"])


@router.get("/dataset-info", response_model=IntentDatasetManifestResponse)
def get_intent_dataset_info(
    principal: CurrentPrincipal,
) -> IntentDatasetManifestResponse:
    """Return 10-class intent dataset stats, class rules, isolation checks & SHA-256 hashes."""
    _ = principal
    return get_intent_dataset_manifest()


@router.get("/experiments", response_model=list[IntentExperimentSummary])
def list_intent_experiments(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[IntentExperimentSummary]:
    """List tenant-scoped Module 10 experiment runs newest-first."""
    return IntentRoutingService(settings).list_experiments(db, principal=principal, limit=limit)


@router.post(
    "/experiments",
    response_model=IntentExperimentDetail,
    status_code=status.HTTP_201_CREATED,
)
def run_intent_experiment(
    payload: IntentExperimentRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> IntentExperimentDetail:
    """Run baselines, compact PyTorch/HF training, INT8/LoRA checks & threshold tuning."""
    require_roles(principal, {"approver", "admin"})
    return IntentRoutingService(settings).run_experiment_suite(
        db,
        principal=principal,
        req=payload,
        correlation_id=correlation_id,
    )


@router.get("/experiments/{experiment_id}", response_model=IntentExperimentDetail)
def get_intent_experiment_detail(
    experiment_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> IntentExperimentDetail:
    """Fetch detailed per-class metrics, confusion matrices, learning curves & routing policy."""
    detail = IntentRoutingService(settings).get_experiment(
        db, principal=principal, experiment_id=experiment_id
    )
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Intent experiment not found.",
        )
    return detail


@router.post("/classify", response_model=IntentClassifyResponse)
def classify_message_intent_route(
    payload: IntentClassifyRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> IntentClassifyResponse:
    """Route one buyer message using validation-frozen confidence thresholds (route-only)."""
    return IntentRoutingService(settings).classify_with_routing(
        db,
        principal=principal,
        req=payload,
        correlation_id=correlation_id,
    )
