"""Module 08 HTTP routes: tiered memory, customer preferences, checkpoint recovery & verifier benchmark."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Response, status

from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.enquiries.errors import ForbiddenError
from apps.api.enquiries.ticket_service import TicketService
from apps.api.memory.schemas import (
    CustomerPreferenceRecord,
    RecoverWorkflowsResponse,
    RetentionApplyRequest,
    RetentionApplyResult,
    TicketMemorySnapshot,
    UpdateCustomerPreferenceRequest,
    UpsertCustomerPreferenceRequest,
    VerifierBenchmarkReport,
)
from apps.api.memory.service import MemoryService
from apps.api.workflow.recovery import (
    recover_paused_workflows,
    resume_workflow_from_checkpoint,
)
from apps.api.workflow.schemas import WorkflowRunDetail
from apps.api.workflow.verifier_benchmark import run_verifier_benchmark

router = APIRouter(prefix="/v1", tags=["module08-memory"])


@router.get("/tickets/{ticket_id}/memory", response_model=TicketMemorySnapshot)
def get_ticket_memory(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> TicketMemorySnapshot:
    """Return rolling summary, active preferences, 4k token budget & filtered excerpts."""
    TicketService(settings).get_ticket_detail(db, ticket_id=ticket_id, principal=principal)
    return MemoryService(settings).get_ticket_memory_snapshot(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
    )


@router.post("/tickets/{ticket_id}/memory/refresh", response_model=TicketMemorySnapshot)
def refresh_ticket_memory(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> TicketMemorySnapshot:
    """Rebuild rolling conversation summary and bounded 4,000-token context on demand."""
    TicketService(settings).get_ticket_detail(db, ticket_id=ticket_id, principal=principal)
    return MemoryService(settings).get_ticket_memory_snapshot(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
    )


@router.post(
    "/tickets/{ticket_id}/memory/retention-apply",
    response_model=RetentionApplyResult,
)
def apply_ticket_retention(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    payload: Annotated[RetentionApplyRequest | None, Body()] = None,
) -> RetentionApplyResult:
    """Apply tenant message retention rules and purge invalidated caches."""
    if principal.role not in {"approver", "admin"}:
        raise ForbiddenError("Only operations approvers or admins can enforce retention purges.")
    return MemoryService(settings).apply_retention_policy(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
        retention_days_override=payload.retention_days_override if payload else None,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.get(
    "/customers/{customer_id}/preferences",
    response_model=list[CustomerPreferenceRecord],
)
def list_customer_preferences(
    customer_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[CustomerPreferenceRecord]:
    """List verified remembered preferences for a customer inside caller tenant."""
    return MemoryService(settings).list_customer_preferences(
        db,
        organisation_id=principal.organisation_id,
        customer_id=customer_id,
    )


@router.post(
    "/customers/{customer_id}/preferences",
    response_model=CustomerPreferenceRecord,
    status_code=status.HTTP_201_CREATED,
)
def upsert_customer_preference(
    customer_id: uuid.UUID,
    payload: UpsertCustomerPreferenceRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> CustomerPreferenceRecord:
    """Store or update a verified customer preference."""
    return MemoryService(settings).upsert_customer_preference(
        db,
        organisation_id=principal.organisation_id,
        customer_id=customer_id,
        req=payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.patch(
    "/customers/{customer_id}/preferences/{pref_id}",
    response_model=CustomerPreferenceRecord,
)
def update_customer_preference(
    customer_id: uuid.UUID,
    pref_id: uuid.UUID,
    payload: UpdateCustomerPreferenceRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> CustomerPreferenceRecord:
    """Correct a remembered customer preference."""
    return MemoryService(settings).update_customer_preference(
        db,
        organisation_id=principal.organisation_id,
        customer_id=customer_id,
        pref_id=pref_id,
        req=payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.delete(
    "/customers/{customer_id}/preferences/{pref_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_customer_preference(
    customer_id: uuid.UUID,
    pref_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> Response:
    """Remove a remembered customer preference and purge caches."""
    MemoryService(settings).delete_customer_preference(
        db,
        organisation_id=principal.organisation_id,
        customer_id=customer_id,
        pref_id=pref_id,
        principal=principal,
        correlation_id=correlation_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/workflows/verifier-benchmark", response_model=VerifierBenchmarkReport)
def get_verifier_benchmark(
    principal: CurrentPrincipal,
    settings: RuntimeSettings,
) -> VerifierBenchmarkReport:
    """Run and return reproducible Single-Workflow vs. Separate-Verifier benchmark."""
    _ = principal
    return run_verifier_benchmark(settings)


@router.post("/workflows/recover", response_model=RecoverWorkflowsResponse)
def recover_workflows_route(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> RecoverWorkflowsResponse:
    """Recover all interrupted/paused workflows idempotently inside caller workspace."""
    if principal.role not in {"approver", "admin"}:
        raise ForbiddenError("Only approvers or admins can trigger workspace workflow recovery.")
    return recover_paused_workflows(
        db,
        settings=settings,
        organisation_id=principal.organisation_id,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.post("/workflows/{run_id}/resume", response_model=WorkflowRunDetail)
def resume_workflow_route(
    run_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> WorkflowRunDetail:
    """Resume one paused workflow run from its durable PostgreSQL checkpoint."""
    detail, _ = resume_workflow_from_checkpoint(
        db,
        settings=settings,
        organisation_id=principal.organisation_id,
        workflow_run_id=run_id,
        principal=principal,
        correlation_id=correlation_id,
    )
    return detail
