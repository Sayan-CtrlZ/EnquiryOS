"""Module 12 REST API routes for pilot rollout, kill switch, recovery, tracing & erasure."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from apps.api.auth.context import require_roles
from apps.api.auth.dependencies import (
    AdminPrincipal,
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.pilot.schemas import (
    BackupRestoreDrillRecord,
    CreatePilotIssueRequest,
    EraseTenantTargetRequest,
    KillSwitchRequest,
    PilotControlState,
    PilotIssueRecord,
    PilotReadinessReport,
    QuoteEvidenceTraceResponse,
    RevertTriggerRequest,
    UpdatePilotControlRequest,
    UpdatePilotIssueRequest,
    VerifiableDeletionReport,
)
from apps.api.pilot.service import PilotOperationsService
from apps.api.scalability.schemas import JobStatusRecord

router = APIRouter(prefix="/v1/pilot", tags=["pilot"])


@router.get("/controls", response_model=PilotControlState)
def get_pilot_controls(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> PilotControlState:
    """Return current pilot rollout stage, kill-switch state, retention & data-flow rules."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).get_control_state(db, principal=principal)


@router.patch("/controls", response_model=PilotControlState)
def update_pilot_controls(
    payload: UpdatePilotControlRequest,
    admin: AdminPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PilotControlState:
    """Transition rollout stage, kill switch, retention windows, or approved data flows."""
    return PilotOperationsService(settings).update_control_state(
        db,
        principal=admin,
        payload=payload,
        correlation_id=correlation_id,
    )


@router.post("/kill-switch", response_model=PilotControlState)
def trigger_kill_switch(
    payload: KillSwitchRequest,
    admin: AdminPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PilotControlState:
    """Instantly halt external sends and revert rollout to manual handling."""
    return PilotOperationsService(settings).engage_kill_switch(
        db,
        principal=admin,
        reason=payload.reason,
        revert_to_manual=payload.revert_to_manual,
        correlation_id=correlation_id,
    )


@router.post("/revert-trigger", response_model=dict[str, object])
def trigger_safety_revert(
    payload: RevertTriggerRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> dict[str, object]:
    """Revert to manual mode immediately on duplicate send, exposure, or wrong pricing."""
    require_roles(principal, {"approver", "admin"})
    state, issue = PilotOperationsService(settings).trigger_safety_revert(
        db,
        principal=principal,
        trigger_type=payload.trigger_type,
        description=payload.description,
        owner_name=payload.owner_name,
        owner_role=payload.owner_role,
        correlation_id=correlation_id,
    )
    return {"control": state.model_dump(mode="json"), "issue": issue.model_dump(mode="json")}


@router.get("/readiness", response_model=PilotReadinessReport)
def get_pilot_readiness(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> PilotReadinessReport:
    """Inspect queue backlog, DLQ count, outbox health, TLS posture & kill-switch alerts."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).get_readiness_report(db, principal=principal)


@router.get("/backup-drills", response_model=list[BackupRestoreDrillRecord])
def list_backup_drills(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[BackupRestoreDrillRecord]:
    """List verified backup restoration rehearsals."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).list_backup_drills(db, principal=principal)


@router.post(
    "/backup-restore-rehearsal",
    response_model=BackupRestoreDrillRecord,
    status_code=status.HTTP_201_CREATED,
)
def run_backup_restore_rehearsal(
    admin: AdminPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> BackupRestoreDrillRecord:
    """Rehearse restoring tenant ticket/quote/audit history into an isolated environment."""
    return PilotOperationsService(settings).run_backup_restore_rehearsal(
        db,
        principal=admin,
        correlation_id=correlation_id,
    )


@router.post("/jobs/{job_id}/recover", response_model=JobStatusRecord)
def recover_quarantined_job(
    job_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> JobStatusRecord:
    """Recover a quarantined failed DLQ job cleanly with full audit logging."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).recover_quarantined_job(
        db,
        principal=principal,
        job_id=job_id,
        correlation_id=correlation_id,
    )


@router.get("/quotes/{quote_id}/trace", response_model=QuoteEvidenceTraceResponse)
def trace_quote_evidence(
    quote_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> QuoteEvidenceTraceResponse:
    """Explain every line, rate/stock snapshot, field span, citation & approval of a quote."""
    return PilotOperationsService(settings).trace_quote_evidence(
        db,
        principal=principal,
        quote_id=quote_id,
    )


@router.post("/erase", response_model=VerifiableDeletionReport)
def erase_tenant_target(
    payload: EraseTenantTargetRequest,
    admin: AdminPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> VerifiableDeletionReport:
    """Delete a customer or knowledge document across DB rows, files, vectors & caches."""
    return PilotOperationsService(settings).erase_target_data(
        db,
        principal=admin,
        target_type=payload.target_type,
        target_id=payload.target_id,
        confirm=payload.confirm,
        correlation_id=correlation_id,
    )


@router.get("/issues", response_model=list[PilotIssueRecord])
def list_pilot_issues(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[PilotIssueRecord]:
    """List open and resolved pilot issues with named owners."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).list_issues(db, principal=principal)


@router.post(
    "/issues",
    response_model=PilotIssueRecord,
    status_code=status.HTTP_201_CREATED,
)
def create_pilot_issue(
    payload: CreatePilotIssueRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PilotIssueRecord:
    """Log an unresolved pilot issue with a mandatory named owner."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).create_issue(
        db,
        principal=principal,
        payload=payload,
        correlation_id=correlation_id,
    )


@router.patch("/issues/{issue_key}", response_model=PilotIssueRecord)
def update_pilot_issue(
    issue_key: str,
    payload: UpdatePilotIssueRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PilotIssueRecord:
    """Update status, owner, or resolution notes on a logged pilot issue."""
    require_roles(principal, {"approver", "admin"})
    return PilotOperationsService(settings).update_issue(
        db,
        principal=principal,
        issue_key=issue_key,
        payload=payload,
        correlation_id=correlation_id,
    )
