"""Scoped worker service identity and tool-execution permission verifier."""

import uuid
from dataclasses import dataclass
from typing import Any

from db.models import Ticket
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import bind_postgres_tenant_context
from apps.api.enquiries.errors import ForbiddenError
from apps.api.quotes.repository import load_catalog_from_db
from apps.api.quotes.schemas import CatalogProductRow

DEFAULT_WORKER_ALLOWED_TOOLS: frozenset[str] = frozenset(
    {
        "extract_enquiry_fields",
        "check_stock",
        "get_rate",
        "calculate_quote",
        "search_knowledge",
    }
)


@dataclass(frozen=True, slots=True)
class WorkerContext:
    """Least-privilege identity bound to a single organisation, job, and ticket."""

    organisation_id: uuid.UUID
    job_id: str
    ticket_id: uuid.UUID
    allowed_tools: frozenset[str] = DEFAULT_WORKER_ALLOWED_TOOLS
    correlation_id: str | None = None


class ScopedToolRunner:
    """Re-verifies tenant scope and tool allowlist at execution time before any action."""

    def __init__(self, context: WorkerContext) -> None:
        self._ctx = context

    def _assert_authorized(
        self,
        session: Session,
        *,
        tool_name: str,
        target_organisation_id: uuid.UUID | None = None,
        target_ticket_id: uuid.UUID | None = None,
    ) -> None:
        if tool_name not in self._ctx.allowed_tools:
            record_audit_event(
                session,
                organisation_id=self._ctx.organisation_id,
                actor_user_id=None,
                actor_role="worker",
                actor_type="worker",
                event_type="model.tool_denied",
                resource_type="worker_tool",
                resource_id=tool_name,
                ticket_id=self._ctx.ticket_id,
                correlation_id=self._ctx.correlation_id,
                diff_summary={"job_id": self._ctx.job_id, "reason": "tool_not_in_allowlist"},
            )
            raise ForbiddenError(
                f"Worker tool '{tool_name}' is denied for job '{self._ctx.job_id}'."
            )

        if (
            target_organisation_id is not None
            and target_organisation_id != self._ctx.organisation_id
        ):
            record_audit_event(
                session,
                organisation_id=self._ctx.organisation_id,
                actor_user_id=None,
                actor_role="worker",
                actor_type="worker",
                event_type="model.cross_tenant_blocked",
                resource_type="worker_tool",
                resource_id=tool_name,
                ticket_id=self._ctx.ticket_id,
                correlation_id=self._ctx.correlation_id,
                diff_summary={"job_id": self._ctx.job_id},
            )
            raise ForbiddenError("Cross-tenant worker access denied.")

        if target_ticket_id is not None:
            if target_ticket_id != self._ctx.ticket_id:
                raise ForbiddenError("Worker cannot operate outside its bound ticket.")
            ticket = session.get(Ticket, target_ticket_id)
            if ticket is None or ticket.organisation_id != self._ctx.organisation_id:
                raise ForbiddenError("Bound ticket not accessible within worker organisation.")

        bind_postgres_tenant_context(session, self._ctx.organisation_id)

    def check_stock_and_rates(
        self,
        session: Session,
        *,
        target_organisation_id: uuid.UUID,
        target_ticket_id: uuid.UUID,
    ) -> list[CatalogProductRow]:
        """Read-only tenant-verified catalog lookup for stock and approved rates."""
        self._assert_authorized(
            session,
            tool_name="check_stock",
            target_organisation_id=target_organisation_id,
            target_ticket_id=target_ticket_id,
        )
        rows = load_catalog_from_db(session, self._ctx.organisation_id)
        record_audit_event(
            session,
            organisation_id=self._ctx.organisation_id,
            actor_user_id=None,
            actor_role="worker",
            actor_type="worker",
            event_type="model.tool_executed",
            resource_type="catalog_rates",
            resource_id=self._ctx.job_id,
            ticket_id=self._ctx.ticket_id,
            correlation_id=self._ctx.correlation_id,
            diff_summary={"tool": "check_stock", "row_count": len(rows)},
        )
        return rows

    def execute_arbitrary_tool(
        self,
        session: Session,
        *,
        tool_name: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Gate arbitrary/privileged tool invocations and block disallowed capabilities."""
        target_org: uuid.UUID | None = None
        if payload and isinstance(payload.get("organisation_id"), uuid.UUID):
            target_org = payload["organisation_id"]
        target_ticket: uuid.UUID | None = None
        if payload and isinstance(payload.get("ticket_id"), uuid.UUID):
            target_ticket = payload["ticket_id"]

        self._assert_authorized(
            session,
            tool_name=tool_name,
            target_organisation_id=target_org,
            target_ticket_id=target_ticket,
        )
