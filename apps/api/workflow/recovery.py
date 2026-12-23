"""Durable PostgreSQL workflow checkpointing, pause tracking & crash/restart recovery."""

import uuid
from typing import Any

from db.models import Approval, Checkpoint, OutboxMessage, Quote, Ticket, WorkflowRun
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import NotFoundError
from apps.api.memory.redis_store import get_redis_store
from apps.api.memory.schemas import RecoverWorkflowsResponse
from apps.api.memory.service import MemoryService
from apps.api.workflow.graph import to_workflow_detail
from apps.api.workflow.schemas import WorkflowRunDetail


def checkpoint_workflow_pause_or_action(
    session: Session,
    *,
    settings: Settings,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID,
    ticket_revision: int,
    node_name: str,
    checkpoint_phase: str,
    status: str,
    pending_approval: bool,
    quote: Quote | None = None,
    outbox: OutboxMessage | None = None,
    idempotency_key: str | None = None,
    extra_state: dict[str, Any] | None = None,
) -> WorkflowRun:
    """Persist durable coordinator pause/action state to PG Checkpoint and Redis progress."""
    run = session.scalar(
        select(WorkflowRun)
        .where(
            WorkflowRun.organisation_id == organisation_id,
            WorkflowRun.ticket_id == ticket_id,
        )
        .order_by(desc(WorkflowRun.created_at))
    )
    if run is None:
        run = WorkflowRun(
            id=f"run_{uuid.uuid4().hex[:12]}",
            organisation_id=organisation_id,
            ticket_id=ticket_id,
            ticket_revision=ticket_revision,
            intent="quote_request",
            status=status,
            current_node=node_name,
            tool_call_count=0,
            max_tool_calls=6,
            error_count=0,
            pending_approval=pending_approval,
            quote_id=quote.id if quote else None,
            pending_outbox_id=outbox.id if outbox else None,
            open_questions_json=[],
            evidence_ids_json=[],
            tool_results_json={},
            state_snapshot={},
        )
        session.add(run)
        session.flush()
    else:
        run.ticket_revision = ticket_revision
        run.status = status
        run.current_node = node_name
        run.pending_approval = pending_approval
        if quote is not None:
            run.quote_id = quote.id
        if outbox is not None:
            run.pending_outbox_id = outbox.id

    latest_step = session.scalar(
        select(Checkpoint.step_index)
        .where(Checkpoint.workflow_run_id == run.id)
        .order_by(desc(Checkpoint.step_index))
    )
    next_step = (latest_step or 0) + 1

    state_payload: dict[str, Any] = {
        "ticket_id": str(ticket_id),
        "ticket_revision": ticket_revision,
        "status": status,
        "pending_approval": pending_approval,
        "quote_id": str(quote.id) if quote else None,
        "quote_revision": quote.quote_revision if quote else None,
        "quote_subtotal": str(quote.goods_subtotal) if quote else None,
        "quote_status": quote.status if quote else None,
        "outbox_id": str(outbox.id) if outbox else None,
        "outbox_status": outbox.status if outbox else None,
        "evidence_ids": list(run.evidence_ids_json or []),
        "error_count": run.error_count,
        **(extra_state or {}),
    }
    session.add(
        Checkpoint(
            organisation_id=organisation_id,
            workflow_run_id=run.id,
            ticket_id=ticket_id,
            node_name=node_name,
            checkpoint_phase=checkpoint_phase,
            step_index=next_step,
            idempotency_key=idempotency_key,
            state_json=state_payload,
        )
    )
    run.state_snapshot = {**(run.state_snapshot or {}), **state_payload}

    get_redis_store(settings).set_run_progress(
        organisation_id,
        run.id,
        {
            "workflow_run_id": run.id,
            "ticket_id": str(ticket_id),
            "ticket_revision": ticket_revision,
            "node_name": node_name,
            "checkpoint_phase": checkpoint_phase,
            "step_index": next_step,
            "status": status,
            "pending_approval": pending_approval,
            "quote_id": str(quote.id) if quote else None,
            "outbox_id": str(outbox.id) if outbox else None,
        },
    )
    return run


def resume_workflow_from_checkpoint(
    session: Session,
    *,
    settings: Settings,
    organisation_id: uuid.UUID,
    workflow_run_id: str,
    principal: AuthPrincipal | None = None,
    correlation_id: str | None = None,
) -> tuple[WorkflowRunDetail, dict[str, int]]:
    """Recover a paused/crashed workflow idempotently from its latest durable PG checkpoint."""
    bind_postgres_tenant_context(session, organisation_id)
    run = session.scalar(
        select(WorkflowRun).where(
            WorkflowRun.id == workflow_run_id,
            WorkflowRun.organisation_id == organisation_id,
        )
    )
    if run is None:
        raise NotFoundError(f"Workflow run {workflow_run_id} not found.")

    latest_cp = session.scalar(
        select(Checkpoint)
        .where(
            Checkpoint.organisation_id == organisation_id,
            Checkpoint.workflow_run_id == run.id,
        )
        .order_by(desc(Checkpoint.step_index), desc(Checkpoint.created_at))
    )
    ticket = session.scalar(
        select(Ticket).where(
            Ticket.id == run.ticket_id,
            Ticket.organisation_id == organisation_id,
        )
    )
    if ticket is None:
        raise NotFoundError(f"Ticket {run.ticket_id} not found.")

    duplicate_sends_prevented = 0
    skipped_settled = 0
    resumed = 0

    # Refresh rolling memory & valid evidence IDs so latest corrected quantities govern recovery
    memory_svc = MemoryService(settings)
    _, _, valid_evidence_ids = memory_svc.compile_ticket_context(
        session,
        organisation_id=organisation_id,
        ticket_id=ticket.id,
    )
    run.evidence_ids_json = valid_evidence_ids

    # Check existing quote & outbox state to prevent duplicate approvals or sends
    active_quotes = session.scalars(
        select(Quote)
        .where(
            Quote.organisation_id == organisation_id,
            Quote.ticket_id == ticket.id,
            Quote.is_valid.is_(True),
        )
        .order_by(desc(Quote.quote_revision))
    ).all()
    latest_quote = (
        active_quotes[0]
        if active_quotes
        else (session.get(Quote, run.quote_id) if run.quote_id else None)
    )

    if latest_quote is not None:
        # Check if outbox already holds a record for this quote or its default idempotency key
        idem_key = f"quote-send:{latest_quote.id}:v{latest_quote.quote_revision}"
        existing_outbox = session.scalar(
            select(OutboxMessage)
            .where(
                OutboxMessage.organisation_id == organisation_id,
                (
                    (OutboxMessage.quote_id == latest_quote.id)
                    | (OutboxMessage.idempotency_key == idem_key)
                ),
            )
            .order_by(desc(OutboxMessage.created_at))
        )
        if existing_outbox is not None:
            run.pending_outbox_id = existing_outbox.id
            duplicate_sends_prevented += 1

        # Count distinct pending/approved decisions on this valid quote; never create duplicates
        if latest_quote.ticket_revision != ticket.revision and latest_quote.is_valid:
            latest_quote.is_valid = False
            latest_quote.status = "invalidated"
            latest_quote.invalidation_reason = (
                f"Superseded by ticket revision v{ticket.revision} during checkpoint recovery."
            )
            run.pending_approval = False
            run.status = "paused_review"
            run.manual_task_reason = (
                f"Ticket updated to rev v{ticket.revision} "
                f"(qty={ticket.requested_total_units}); review updated specs before quoting."
            )
            resumed += 1
        elif latest_quote.status == "in_review":
            # Ensure exactly ONE pending approval action remains intact
            run.quote_id = latest_quote.id
            run.pending_approval = True
            run.status = "paused_approval"
            run.current_node = "awaiting_approval"
            resumed += 1
        elif latest_quote.status in {"approved", "sent"}:
            run.quote_id = latest_quote.id
            run.pending_approval = False
            if existing_outbox is not None or latest_quote.status == "sent":
                run.status = "completed"
                run.current_node = "dispatched"
                skipped_settled += 1
            else:
                # Re-verify approved decision without creating duplicate outbox or approval
                approved_row = session.scalar(
                    select(Approval).where(
                        Approval.quote_id == latest_quote.id,
                        Approval.quote_revision == latest_quote.quote_revision,
                        Approval.decision == "approved",
                    )
                )
                if approved_row is not None:
                    run.status = "paused_before_send"
                    run.current_node = "before_outbox_send"
                    resumed += 1
                else:
                    skipped_settled += 1
        else:
            skipped_settled += 1
    else:
        run.pending_approval = False
        resumed += 1

    run.ticket_revision = ticket.revision
    if latest_cp is not None:
        run.resumed_from_checkpoint_id = latest_cp.id

    next_step = (latest_cp.step_index if latest_cp is not None else 0) + 1
    recovery_state: dict[str, Any] = {
        "ticket_id": str(ticket.id),
        "ticket_revision": ticket.revision,
        "requested_total_units": ticket.requested_total_units,
        "quantities_by_size": ticket.quantities_by_size,
        "resumed_from_checkpoint_id": str(latest_cp.id) if latest_cp else None,
        "pending_approval": run.pending_approval,
        "quote_id": str(run.quote_id) if run.quote_id else None,
        "pending_outbox_id": str(run.pending_outbox_id) if run.pending_outbox_id else None,
        "evidence_ids": valid_evidence_ids,
        "duplicate_sends_prevented": duplicate_sends_prevented,
    }
    session.add(
        Checkpoint(
            organisation_id=organisation_id,
            workflow_run_id=run.id,
            ticket_id=ticket.id,
            node_name=run.current_node,
            checkpoint_phase="resumed",
            step_index=next_step,
            idempotency_key=f"resume:{run.id}:t{ticket.revision}:s{next_step}",
            state_json=recovery_state,
        )
    )
    run.state_snapshot = {**(run.state_snapshot or {}), **recovery_state}

    get_redis_store(settings).set_run_progress(
        organisation_id,
        run.id,
        {
            "workflow_run_id": run.id,
            "ticket_id": str(ticket.id),
            "ticket_revision": ticket.revision,
            "checkpoint_phase": "resumed",
            "status": run.status,
            "pending_approval": run.pending_approval,
            "duplicate_sends_prevented": duplicate_sends_prevented,
        },
    )

    record_audit_event(
        session,
        organisation_id=organisation_id,
        actor_user_id=principal.user_id if principal else None,
        actor_role=principal.role if principal else "worker",
        actor_type="human" if principal else "worker",
        event_type="workflow.resumed_from_checkpoint",
        resource_type="workflow_run",
        resource_id=run.id,
        ticket_id=ticket.id,
        correlation_id=correlation_id,
        diff_summary={
            "ticket_revision": ticket.revision,
            "requested_total_units": ticket.requested_total_units,
            "pending_approval": run.pending_approval,
            "duplicate_sends_prevented": duplicate_sends_prevented,
        },
    )
    session.commit()
    session.refresh(run)
    return to_workflow_detail(session, run, settings=settings), {
        "resumed": resumed,
        "skipped_settled": skipped_settled,
        "duplicate_sends_prevented": duplicate_sends_prevented,
    }


def recover_paused_workflows(
    session: Session,
    *,
    settings: Settings,
    organisation_id: uuid.UUID,
    principal: AuthPrincipal | None = None,
    correlation_id: str | None = None,
) -> RecoverWorkflowsResponse:
    """Scan paused or interrupted workflows for an org (worker restart recovery)."""
    bind_postgres_tenant_context(session, organisation_id)
    paused_runs = session.scalars(
        select(WorkflowRun)
        .where(
            WorkflowRun.organisation_id == organisation_id,
            WorkflowRun.status.in_(
                ["running", "paused_approval", "paused_before_send", "paused_review"]
            ),
        )
        .order_by(WorkflowRun.created_at)
    ).all()

    resumed_count = 0
    skipped_settled = 0
    duplicate_sends_prevented = 0
    resumed_ids: list[str] = []

    for run in paused_runs:
        _, stats = resume_workflow_from_checkpoint(
            session,
            settings=settings,
            organisation_id=organisation_id,
            workflow_run_id=run.id,
            principal=principal,
            correlation_id=correlation_id,
        )
        resumed_count += stats["resumed"]
        skipped_settled += stats["skipped_settled"]
        duplicate_sends_prevented += stats["duplicate_sends_prevented"]
        if stats["resumed"] > 0:
            resumed_ids.append(run.id)

    return RecoverWorkflowsResponse(
        resumed_count=resumed_count,
        skipped_already_settled=skipped_settled,
        duplicate_sends_prevented=duplicate_sends_prevented,
        resumed_run_ids=resumed_ids,
    )
