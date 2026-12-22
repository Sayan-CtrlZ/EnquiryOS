"""Single stateful LangGraph coordinator for Module 05 enquiry & quote workflows."""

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
    """Compact typed state passed across LangGraph coordinator nodes."""

    workflow_run_id: str
    intent: WorkflowIntent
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
    max_tool_calls: int = 6,
) -> WorkflowRun:
    """Execute the single LangGraph workflow coordinator and persist checkpoints."""
    t0 = time.monotonic()
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    run_row = WorkflowRun(
        id=run_id,
        organisation_id=organisation_id,
        ticket_id=ticket_id,
        message_id=message_id,
        correlation_id=correlation_id,
        intent="quote_request",
        status="running",
        current_node="intake_and_classify",
        tool_call_count=0,
        max_tool_calls=max_tool_calls,
        state_snapshot={},
    )
    session.add(run_row)
    session.flush()

    executor = WorkflowToolExecutor(
        organisation_id=organisation_id,
        workflow_run_id=run_id,
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        max_tool_calls=max_tool_calls,
    )

    def save_checkpoint(state: CoordinatorState, node_name: str, step_idx: int) -> None:
        compact: dict[str, Any] = {
            "intent": state.get("intent"),
            "status": state.get("status"),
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
                node_name=node_name,
                step_index=step_idx,
                state_json=compact,
            )
        )

    def intake_and_classify(state: CoordinatorState) -> CoordinatorState:
        intent = classify_message_intent(text=raw_text, fields=fields)
        next_state: CoordinatorState = {
            **state,
            "intent": intent,
            "current_node": "intake_and_classify",
            "step_index": 1,
            "status": "running",
            "notes": [f"Classified intent={intent}"],
        }
        save_checkpoint(next_state, "intake_and_classify", 1)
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
        step_idx = state.get("step_index", 1) + 1
        if principal is not None:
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
            notes.append(f"Policy search status={search_res.status}")
            next_state: CoordinatorState = {
                **state,
                "current_node": "retrieve_policy",
                "step_index": step_idx,
                "status": "paused_review",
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
                "manual_task_reason": "Policy question routed for authenticated staff retrieval.",
                "notes": notes,
            }
        save_checkpoint(next_state, "retrieve_policy", step_idx)
        return next_state

    def route_complaint(state: CoordinatorState) -> CoordinatorState:
        step_idx = state.get("step_index", 1) + 1
        notes = [*state.get("notes", []), "Escalated complaint directly to staff queue"]
        next_state: CoordinatorState = {
            **state,
            "current_node": "route_complaint",
            "step_index": step_idx,
            "status": "paused_review",
            "manual_task_reason": "Complaint detected; staff escalation required before any quote.",
            "notes": notes,
        }
        save_checkpoint(next_state, "route_complaint", step_idx)
        return next_state

    def run_commercial_tools(state: CoordinatorState) -> CoordinatorState:
        step_idx = state.get("step_index", 1) + 1
        notes = list(state.get("notes", []))

        if not is_complete or not fields.quantities_by_size:
            next_state: CoordinatorState = {
                **state,
                "current_node": "run_commercial_tools",
                "step_index": step_idx,
                "status": "paused_clarification",
                "manual_task_reason": "Incomplete enquiry specifications or missing size split.",
                "notes": [*notes, "Paused for buyer clarification before tool calls"],
            }
            save_checkpoint(next_state, "run_commercial_tools", step_idx)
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
                "manual_task_reason": "No unique catalog SKU matched enquiry attributes.",
                "notes": [*notes, "Manual SKU selection required"],
            }
            save_checkpoint(next_state, "run_commercial_tools", step_idx)
            return next_state

        try:
            calc = executor.run_calculate_quote(
                session,
                sku=sku,
                size_quantities=fields.quantities_by_size,
            )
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
                "manual_task_reason": f"Tool {exc.code}: {exc.message}",
                "notes": [*notes, f"Tool blocked ({exc.code}); escalated to manual task"],
            }

        save_checkpoint(next_state, "run_commercial_tools", step_idx)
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
    final_state = cast(CoordinatorState, graph.invoke({"workflow_run_id": run_id}))

    elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
    run_row.intent = final_state.get("intent", "quote_request")
    run_row.status = final_state.get("status", "completed")
    run_row.current_node = final_state.get("current_node", "intake_and_classify")
    run_row.tool_call_count = executor.call_count
    run_row.latency_ms = elapsed_ms
    run_row.manual_task_reason = final_state.get("manual_task_reason")
    run_row.state_snapshot = {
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
            "tool_call_count": executor.call_count,
            "latency_ms": elapsed_ms,
        },
    )
    return run_row


def to_workflow_detail(session: Session, run: WorkflowRun) -> WorkflowRunDetail:
    """Serialize a WorkflowRun along with its ToolCall and Checkpoint records."""
    calls = session.scalars(
        select(ToolCall)
        .where(ToolCall.workflow_run_id == run.id)
        .order_by(ToolCall.created_at)
    ).all()
    cps = session.scalars(
        select(Checkpoint)
        .where(Checkpoint.workflow_run_id == run.id)
        .order_by(Checkpoint.step_index)
    ).all()
    return WorkflowRunDetail(
        id=run.id,
        ticket_id=run.ticket_id,
        message_id=run.message_id,
        correlation_id=run.correlation_id,
        intent=run.intent,
        status=run.status,
        current_node=run.current_node,
        tool_call_count=run.tool_call_count,
        max_tool_calls=run.max_tool_calls,
        latency_ms=run.latency_ms,
        manual_task_reason=run.manual_task_reason,
        state_snapshot=run.state_snapshot or {},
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
                node_name=cp.node_name,
                step_index=cp.step_index,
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
    return [to_workflow_detail(session, r) for r in runs]


_ = Decimal("0.00")
