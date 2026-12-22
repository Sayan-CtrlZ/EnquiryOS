"""Module 02 & 03 persistent API routes (/v1/messages, /v1/tickets, /v1/quotes)."""

import uuid
from typing import Annotated

from db.models import Ticket, WorkflowRun
from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.enquiries.errors import ForbiddenError, NotFoundError
from apps.api.enquiries.ticket_schemas import (
    ApproveQuoteRequest,
    CreateQuoteRequest,
    IngestMessageRequest,
    IngestMessageResponse,
    PersistedQuoteSummary,
    SendQuoteRequest,
    TicketDetailResponse,
    TicketListItem,
    TicketPatchRequest,
)
from apps.api.enquiries.ticket_service import TicketService
from apps.api.quotes.quote_service import QuoteService
from apps.api.workflow.graph import list_workflow_runs_for_ticket, to_workflow_detail
from apps.api.workflow.schemas import WorkflowRunDetail

router = APIRouter(prefix="/v1", tags=["module02-03"])


@router.post(
    "/messages",
    response_model=IngestMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def ingest_message(
    payload: IngestMessageRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> IngestMessageResponse:
    """Persist inbound buyer message idempotently inside verified workspace."""
    service = TicketService(settings)
    return service.ingest_message(
        db,
        payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.get("/tickets", response_model=list[TicketListItem])
def list_tickets(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    stage: Annotated[str | None, Query()] = None,
) -> list[TicketListItem]:
    """List persistent enquiry tickets scoped by workspace and staff role."""
    service = TicketService(settings)
    return service.list_tickets(db, stage=stage, principal=principal)


@router.get("/tickets/{ticket_id}", response_model=TicketDetailResponse)
def get_ticket(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> TicketDetailResponse:
    """Return full ticket state, messages, history, and quotes within verified tenant."""
    service = TicketService(settings)
    return service.get_ticket_detail(db, ticket_id=ticket_id, principal=principal)


@router.patch("/tickets/{ticket_id}", response_model=TicketDetailResponse)
def patch_ticket(
    ticket_id: uuid.UUID,
    payload: TicketPatchRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> TicketDetailResponse:
    """Update ticket fields, owner, or stage with expected_revision optimistic locking."""
    service = TicketService(settings)
    return service.patch_ticket(
        db,
        ticket_id=ticket_id,
        req=payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.post(
    "/quotes",
    response_model=PersistedQuoteSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_quote(
    payload: CreateQuoteRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PersistedQuoteSummary:
    """Compute a deterministic revisioned quote from DB catalog/inventory and save."""
    return QuoteService(settings).create_quote(
        db,
        payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.post("/quotes/{quote_id}/approve", response_model=PersistedQuoteSummary)
def approve_quote(
    quote_id: uuid.UUID,
    payload: ApproveQuoteRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PersistedQuoteSummary:
    """Approve or reject a specific quote revision (Approver or authorized Admin only)."""
    return QuoteService(settings).approve_quote(
        db,
        quote_id=quote_id,
        req=payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.post("/quotes/{quote_id}/send", response_model=PersistedQuoteSummary)
def send_quote(
    quote_id: uuid.UUID,
    payload: SendQuoteRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> PersistedQuoteSummary:
    """Dispatch an approved quote via verified re-check & simulator (Approver only)."""
    return QuoteService(settings).send_quote(
        db,
        quote_id=quote_id,
        req=payload,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.get("/quotes/{quote_id}/pdf")
def download_quote_pdf(
    quote_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> Response:
    """Return versioned PDF quotation draft for the verified tenant caller."""
    pdf_bytes, rev = QuoteService(settings).get_quote_pdf(
        db,
        quote_id=quote_id,
        principal=principal,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="quote-v{rev}.pdf"'},
    )


@router.get("/workflows", response_model=list[WorkflowRunDetail])
def list_workflows(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    ticket_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[WorkflowRunDetail]:
    """List LangGraph coordinator runs, tool calls, and checkpoints."""
    if ticket_id is not None and principal.role == "sales_rep":
        t = db.get(Ticket, ticket_id)
        if t is None or t.organisation_id != principal.organisation_id:
            raise NotFoundError(f"Ticket {ticket_id} not found.")
        if t.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives cannot inspect unassigned workflows.")
    runs = list_workflow_runs_for_ticket(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
        settings=settings,
    )
    if principal.role == "sales_rep" and ticket_id is None:
        owned_ids = set(
            db.scalars(
                select(Ticket.id).where(
                    Ticket.organisation_id == principal.organisation_id,
                    Ticket.owner_id == principal.user_id,
                )
            ).all()
        )
        runs = [r for r in runs if r.ticket_id in owned_ids]
    return runs


@router.get("/workflows/{run_id}", response_model=WorkflowRunDetail)
def get_workflow_run(
    run_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> WorkflowRunDetail:
    """Return full workflow run details including bounded tool calls and checkpoints."""
    run = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.id == run_id,
            WorkflowRun.organisation_id == principal.organisation_id,
        )
    )
    if run is None:
        raise NotFoundError(f"Workflow run {run_id} not found.")
    if principal.role == "sales_rep":
        ticket = db.get(Ticket, run.ticket_id)
        if ticket is None or ticket.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives cannot inspect unassigned workflows.")
    return to_workflow_detail(db, run, settings=settings)
