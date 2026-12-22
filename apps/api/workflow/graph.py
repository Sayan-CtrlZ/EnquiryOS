"""Single stateful LangGraph coordinator for Modules 05 & 08 enquiry/memory workflows."""

import re
import time
import uuid
from decimal import Decimal
from typing import Any, TypedDict, cast

from db.models import Checkpoint, ToolCall, WorkflowRun
from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal
from apps.api.config import Settings
from apps.api.enquiries.schemas import ExtractedEnquiryFields
from apps.api.knowledge.schemas import SearchRequest
from apps.api.knowledge.service import KnowledgeService
from apps.api.memory.redis_store import get_redis_store
from apps.api.workflow.schemas import (
    CheckpointSummary,
    ToolCallSummary,
    WorkflowIntent,
    WorkflowRunDetail,
)
from apps.api.workflow.tools import (
    ToolValidationError,
    WorkflowToolExecutor,
    resolve_sku_for_fields,
)

_COMPLAINT_RE = re.compile(
    r"\b(?:complaint|defective|damaged|wrong\s+order|late\s+delivery|refund|missing\s+shipment)\b",
    re.IGNORECASE,
)
_POLICY_QUESTION_RE = re.compile(
    r"(?:\bpolicy\b|\bqualify\b|\bshipping\s+rule|\binternational\s+shipping\b|"
    r"\bpayment\s+terms\b|\blead\s+time|\bfaq\b)",
    re.IGNORECASE,
)


class CoordinatorState(TypedDict, total=False):
    """Strictly typed coordinator state containing all Module 08 required fields."""

    workflow_run_id: str
    ticket_id: str
    intent: WorkflowIntent
    open_questions: list[str]
    evidence_ids: list[str]
    tool_results: dict[str, Any]
    revision: int
    pending_approval: bool
    error_count: int
    quote_id: str | None
    quote_revision: int | None
    status: str
    current_node: str
    step_index: int
    sku: str | None
    goods_subtotal: str | None
    discount_total: str | None
    currency: str | None
    has_stock_shortfall: bool
    policy_status: str | None
    policy_answer: str | None
    manual_task_reason: str | None
    notes: list[str]


def classify_message_intent(
    *,
    text: str,
    fields: ExtractedEnquiryFields,
) -> WorkflowIntent:
    """Deterministically classify buyer message intent for workflow routing."""
    if _COMPLAINT_RE.search(text):
        return "complaint"
    has_qty_or_product = bool(
        fields.product or fields.requested_total_units or fields.quantities_by_size
    )
    if _POLICY_QUESTION_RE.search(text) and not has_qty_or_product:
        return "policy_question"
    if fields.requested_total_units and not fields.quantities_by_size:
        return "clarification"
    return "quote_request"


def run_enquiry_workflow(
    session: Session,
    *,
    settings: Settings,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID,
    message_id: uuid.UUID | None,
    raw_text: str,
    fields: ExtractedEnquiryFields,
    is_complete: bool,
    principal: AuthPrincipal | None,
    correlation_id: str | None,
    ticket_revision: int = 1,
    open_questions: list[str] | None = None,
    evidence_ids: list[str] | None = None,
    max_tool_calls: int = 6,
) -> WorkflowRun:
    """Execute the single LangGraph coordinator and persist durable PG & Redis state."""
    t0 = time.monotonic()
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    init_questions = list(open_questions or [])
    init_evidence = list(evidence_ids or [])

    run_row = WorkflowRun(
        id=run_id,
        organisation_id=organisation_id,
        ticket_id=ticket_id,
        ticket_revision=ticket_revision,
        message_id=message_id,
        correlation_id=correlation_id,
        intent="quote_request",
        status="running",
        current_node="intake_and_classify",
        tool_call_count=0,
        max_tool_calls=max_tool_calls,
        error_count=0,
        pending_approval=False,
        open_questions_json=init_questions,
        evidence_ids_json=init_evidence,
        tool_results_json={},
        state_snapshot={},
    )
    session.add(run_row)
    session.flush()

    redis_store = get_redis_store(settings)
    executor = WorkflowToolExecutor(
        organisation_id=organisation_id,
        workflow_run_id=run_id,
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        max_tool_calls=max_tool_calls,
    )

    def save_checkpoint(
        state: CoordinatorState,
        node_name: str,
        step_idx: int,
        *,
        checkpoint_phase: str = "node_complete",
        idempotency_key: str | None = None,
    ) -> None:
        compact: dict[str, Any] = {
            "ticket_id": str(ticket_id),
            "ticket_revision": state.get("revision", ticket_revision),
            "intent": state.get("intent"),
            "status": state.get("status"),
            "open_questions": state.get("open_questions", []),
            "evidence_ids": state.get("evidence_ids", []),
            "tool_results": state.get("tool_results", {}),
            "pending_approval": state.get("pending_approval", False),
            "error_count": state.get("error_count", executor.error_count),
            "sku": state.get("sku"),
            "goods_subtotal": state.get("goods_subtotal"),
            "currency": state.get("currency"),
            "has_stock_shortfall": state.get("has_stock_shortfall"),
            "policy_status": state.get("policy_status"),
            "manual_task_reason": state.get("manual_task_reason"),
            "notes": state.get("notes", []),
        }
        session.add(
            Checkpoint(
                organisation_id=organisation_id,
                workflow_run_id=run_id,
                ticket_id=ticket_id,
                node_name=node_name,
                checkpoint_phase=checkpoint_phase,
                step_index=step_idx,
                idempotency_key=idempotency_key,
                state_json=compact,
            )
        )
        redis_store.set_run_progress(
            organisation_id,
            run_id,
            {
                "workflow_run_id": run_id,
                "ticket_id": str(ticket_id),
                "ticket_revision": state.get("revision", ticket_revision),
                "node_name": node_name,
                "checkpoint_phase": checkpoint_phase,
                "step_index": step_idx,
                "status": state.get("status"),
                "pending_approval": state.get("pending_approval", False),
                "error_count": state.get("error_count", executor.error_count),
            },
        )

    def intake_and_classify(state: CoordinatorState) -> CoordinatorState:
        intent = classify_message_intent(text=raw_text, fields=fields)
        next_state: CoordinatorState = {
            **state,
            "ticket_id": str(ticket_id),
            "revision": ticket_revision,
            "intent": intent,
            "open_questions": init_questions,
            "evidence_ids": init_evidence,
            "tool_results": {},
            "pending_approval": False,
            "error_count": 0,
            "current_node": "intake_and_classify",
            "step_index": 1,
            "status": "running",
            "notes": [f"Classified intent={intent} rev=v{ticket_revision}"],
        }
        save_checkpoint(next_state, "intake_and_classify", 1, checkpoint_phase="node_complete")
        return next_state

    def route_after_intake(state: CoordinatorState) -> str:
        intent = state.get("intent", "quote_request")
        if intent == "policy_question":
            return "retrieve_policy"
        if intent == "complaint":
            return "route_complaint"
        return "run_commercial_tools"

    def retrieve_policy(state: CoordinatorState) -> CoordinatorState:
        notes = list(state.get("notes", []))
        evidence_ids_list = list(state.get("evidence_ids", []))
        tool_results = dict(state.get("tool_results", {}))
        step_idx = state.get("step_index", 1) + 1

        if principal is not None:
            save_checkpoint(
                state,
                "retrieve_policy",
                step_idx,
                checkpoint_phase="before_external_action",
            )
            search_res = KnowledgeService(settings).search(
                session,
                principal=principal,
                req=SearchRequest(query=raw_text[:900], top_k=3),
                correlation_id=correlation_id,
            )
            executor.record_external_tool(
                session,
                tool_name="search_knowledge",
                raw_args={"top_k": 3},
                outcome="ok" if search_res.status == "answered" else "needs_review",
                elapsed_ms=search_res.elapsed_ms,
            )
            for cit in search_res.citations:
                cid = f"doc:{cit.document_id}:c:{cit.chunk_id}"
                if cid not in evidence_ids_list:
                    evidence_ids_list.append(cid)
            tool_results["search_knowledge"] = {
                "status": search_res.status,
                "citations_count": len(search_res.citations),
            }
            notes.append(f"Policy search status={search_res.status}")
            next_state: CoordinatorState = {
                **state,
                "current_node": "retrieve_policy",
                "step_index": step_idx + 1,
                "status": "paused_review",
                "evidence_ids": evidence_ids_list,
                "tool_results": tool_results,
                "error_count": executor.error_count,
                "policy_status": search_res.status,
                "policy_answer": search_res.answer[:300],
                "manual_task_reason": (
                    search_res.needs_review_reason
                    or "Policy answer ready for staff review."
                ),
                "notes": notes,
            }
        else:
            next_state = {
                **state,
                "current_node": "retrieve_policy",
                "step_index": step_idx,
                "status": "paused_review",
                "error_count": executor.error_count,
                "manual_task_reason": "Policy question routed for authenticated staff retrieval.",
                "notes": notes,
            }
        save_checkpoint(
            next_state,
            "retrieve_policy",
            next_state["step_index"],
            checkpoint_phase="before_pause",
        )
        return next_state

    def route_complaint(state: CoordinatorState) -> CoordinatorState:
        step_idx = state.get("step_index", 1) + 1
        notes = [*state.get("notes", []), "Escalated complaint directly to staff queue"]
        next_state: CoordinatorState = {
            **state,
            "current_node": "route_complaint",
            "step_index": step_idx,
            "status": "paused_review",
            "error_count": executor.error_count,
            "manual_task_reason": "Complaint detected; staff escalation required before any quote.",
            "notes": notes,
        }
        save_checkpoint(next_state, "route_complaint", step_idx, checkpoint_phase="before_pause")
        return next_state

    def run_commercial_tools(state: CoordinatorState) -> CoordinatorState:
        step_idx = state.get("step_index", 1) + 1
        notes = list(state.get("notes", []))
        tool_results = dict(state.get("tool_results", {}))
        questions = list(state.get("open_questions", []))

        if not is_complete or not fields.quantities_by_size:
            if not questions and not fields.quantities_by_size:
                questions.append("Provide size-wise quantity breakdown.")
            next_state: CoordinatorState = {
                **state,
                "current_node": "run_commercial_tools",
                "step_index": step_idx,
                "status": "paused_clarification",
                "open_questions": questions,
                "error_count": executor.error_count,
                "manual_task_reason": "Incomplete enquiry specifications or missing size split.",
                "notes": [*notes, "Paused for buyer clarification before tool calls"],
            }
            save_checkpoint(
                next_state,
                "run_commercial_tools",
                step_idx,
                checkpoint_phase="before_pause",
            )
            return next_state

        sku = resolve_sku_for_fields(
            session,
            organisation_id=organisation_id,
            product_name=fields.product,
            colour=fields.colour,
            material=fields.material,
            gsm=fields.gsm,
        )
        if sku is None:
            next_state = {
                **state,
                "current_node": "run_commercial_tools",
                "step_index": step_idx,
                "status": "paused_manual_task",
                "error_count": executor.error_count,
                "manual_task_reason": "No unique catalog SKU matched enquiry attributes.",
                "notes": [*notes, "Manual SKU selection required"],
            }
            save_checkpoint(
                next_state,
                "run_commercial_tools",
                step_idx,
                checkpoint_phase="before_pause",
            )
            return next_state

        save_checkpoint(
            {**state, "sku": sku},
            "run_commercial_tools",
            step_idx,
            checkpoint_phase="before_external_action",
        )
        step_idx += 1

        try:
            calc = executor.run_calculate_quote(
                session,
                sku=sku,
                size_quantities=fields.quantities_by_size,
            )
            tool_results["calculate_quote"] = {
                "sku": sku,
                "goods_subtotal": f"{calc.goods_subtotal:.2f}",
                "discount_total": f"{calc.discount_total:.2f}",
                "currency": calc.currency,
                "has_stock_shortfall": calc.has_stock_shortfall,
            }
            notes.append(
                f"Calculated {calc.currency} {calc.goods_subtotal:.2f} for {sku}"
            )
            status_val = "paused_review" if calc.has_stock_shortfall else "completed"
            manual_reason = (
                "Stock shortfall detected; inspect available alternatives before quoting."
                if calc.has_stock_shortfall
                else None
            )
            next_state = {
                **state,
                "current_node": "run_commercial_tools",
                "step_index": step_idx,
                "status": status_val,
                "sku": sku,
                "tool_results": tool_results,
                "error_count": executor.error_count,
                "goods_subtotal": f"{calc.goods_subtotal:.2f}",
                "discount_total": f"{calc.discount_total:.2f}",
                "currency": calc.currency,
                "has_stock_shortfall": calc.has_stock_shortfall,
                "manual_task_reason": manual_reason,
                "notes": notes,
            }
        except ToolValidationError as exc:
            next_state = {
                **state,
                "current_node": "run_commercial_tools",
                "step_index": step_idx,
                "status": "paused_manual_task",
                "sku": sku,
                "tool_results": tool_results,
                "error_count": executor.error_count,
                "manual_task_reason": f"Tool {exc.code}: {exc.message}",
                "notes": [*notes, f"Tool blocked ({exc.code}); escalated to manual task"],
            }

        save_checkpoint(
            next_state,
            "run_commercial_tools",
            step_idx,
            checkpoint_phase=(
                "before_pause" if next_state["status"].startswith("paused_") else "node_complete"
            ),
        )
        return next_state

    builder: Any = StateGraph(cast(Any, CoordinatorState))
    builder.add_node("intake_and_classify", intake_and_classify)
    builder.add_node("retrieve_policy", retrieve_policy)
    builder.add_node("route_complaint", route_complaint)
    builder.add_node("run_commercial_tools", run_commercial_tools)

    builder.add_edge(START, "intake_and_classify")
    builder.add_conditional_edges(
        "intake_and_classify",
        route_after_intake,
        {
            "retrieve_policy": "retrieve_policy",
            "route_complaint": "route_complaint",
            "run_commercial_tools": "run_commercial_tools",
        },
    )
    builder.add_edge("retrieve_policy", END)
    builder.add_edge("route_complaint", END)
    builder.add_edge("run_commercial_tools", END)

    graph = builder.compile()
    final_state = cast(
        CoordinatorState,
        graph.invoke(
            {
                "workflow_run_id": run_id,
                "ticket_id": str(ticket_id),
                "revision": ticket_revision,
                "open_questions": init_questions,
                "evidence_ids": init_evidence,
                "tool_results": {},
                "pending_approval": False,
                "error_count": 0,
            }
        ),
    )

    elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
    run_row.intent = final_state.get("intent", "quote_request")
    run_row.status = final_state.get("status", "completed")
    run_row.current_node = final_state.get("current_node", "intake_and_classify")
    run_row.tool_call_count = executor.call_count
    run_row.error_count = final_state.get("error_count", executor.error_count)
    run_row.pending_approval = final_state.get("pending_approval", False)
    run_row.open_questions_json = list(final_state.get("open_questions", []))
    run_row.evidence_ids_json = list(final_state.get("evidence_ids", []))
    run_row.tool_results_json = dict(final_state.get("tool_results", {}))
    run_row.latency_ms = elapsed_ms
    run_row.manual_task_reason = final_state.get("manual_task_reason")
    run_row.state_snapshot = {
        "ticket_id": str(ticket_id),
        "ticket_revision": ticket_revision,
        "sku": final_state.get("sku"),
        "goods_subtotal": final_state.get("goods_subtotal"),
        "currency": final_state.get("currency"),
        "has_stock_shortfall": final_state.get("has_stock_shortfall", False),
        "policy_status": final_state.get("policy_status"),
        "notes": final_state.get("notes", []),
    }

    record_audit_event(
        session,
        organisation_id=organisation_id,
        actor_user_id=principal.user_id if principal is not None else None,
        actor_role=principal.role if principal is not None else "worker",
        actor_type="worker",
        event_type="workflow.executed",
        resource_type="workflow_run",
        resource_id=run_id,
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        diff_summary={
            "intent": run_row.intent,
            "status": run_row.status,
            "ticket_revision": ticket_revision,
            "tool_call_count": executor.call_count,
            "error_count": run_row.error_count,
            "evidence_count": len(run_row.evidence_ids_json),
            "latency_ms": elapsed_ms,
        },
    )
    return run_row


def to_workflow_detail(
    session: Session,
    run: WorkflowRun,
    *,
    settings: Settings | None = None,
) -> WorkflowRunDetail:
    """Serialize a WorkflowRun along with its ToolCall, Checkpoint, and Redis progress."""
    calls = session.scalars(
        select(ToolCall)
        .where(ToolCall.workflow_run_id == run.id)
        .order_by(ToolCall.created_at)
    ).all()
    cps = session.scalars(
        select(Checkpoint)
        .where(Checkpoint.workflow_run_id == run.id)
        .order_by(Checkpoint.step_index, Checkpoint.created_at)
    ).all()
    redis_progress = (
        get_redis_store(settings).get_run_progress(run.organisation_id, run.id)
        if settings is not None
        else None
    )
    return WorkflowRunDetail(
        id=run.id,
        ticket_id=run.ticket_id,
        ticket_revision=run.ticket_revision,
        message_id=run.message_id,
        correlation_id=run.correlation_id,
        intent=run.intent,
        status=run.status,
        current_node=run.current_node,
        tool_call_count=run.tool_call_count,
        max_tool_calls=run.max_tool_calls,
        error_count=run.error_count,
        pending_approval=run.pending_approval,
        quote_id=run.quote_id,
        pending_outbox_id=run.pending_outbox_id,
        resumed_from_checkpoint_id=run.resumed_from_checkpoint_id,
        latency_ms=run.latency_ms,
        manual_task_reason=run.manual_task_reason,
        open_questions=list(run.open_questions_json or []),
        evidence_ids=list(run.evidence_ids_json or []),
        tool_results=dict(run.tool_results_json or {}),
        state_snapshot=run.state_snapshot or {},
        redis_progress=redis_progress,
        tool_calls=[
            ToolCallSummary(
                id=c.id,
                tool_name=c.tool_name,
                redacted_args=c.redacted_args,
                outcome=c.outcome,
                error_code=c.error_code,
                duration_ms=c.duration_ms,
                created_at=c.created_at,
            )
            for c in calls
        ],
        checkpoints=[
            CheckpointSummary(
                id=cp.id,
                ticket_id=cp.ticket_id,
                node_name=cp.node_name,
                checkpoint_phase=cp.checkpoint_phase,
                step_index=cp.step_index,
                idempotency_key=cp.idempotency_key,
                state_json=cp.state_json or {},
                created_at=cp.created_at,
            )
            for cp in cps
        ],
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def list_workflow_runs_for_ticket(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID | None = None,
    settings: Settings | None = None,
) -> list[WorkflowRunDetail]:
    """List workflow runs within a verified organisation."""
    stmt = (
        select(WorkflowRun)
        .where(WorkflowRun.organisation_id == organisation_id)
        .order_by(desc(WorkflowRun.created_at))
        .limit(20)
    )
    if ticket_id is not None:
        stmt = stmt.where(WorkflowRun.ticket_id == ticket_id)
    runs = session.scalars(stmt).all()
    return [to_workflow_detail(session, r, settings=settings) for r in runs]


_ = Decimal("0.00")
