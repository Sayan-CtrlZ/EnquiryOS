"""Module 07 staff daily workspace routes: overview, customers, unmerge, reminders & CSV."""

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Query, status
from pydantic import BaseModel

from apps.api.auth.dependencies import (
    AdminPrincipal,
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.enquiries.ticket_schemas import TicketDetailResponse
from apps.api.enquiries.ticket_service import TicketService
from apps.api.workspace.catalog_import import (
    commit_catalog_csv,
    get_catalog_overview,
    parse_and_validate_catalog_csv,
)
from apps.api.workspace.dashboard import (
    build_overview_dashboard,
    get_customer_detail,
    list_customers_for_workspace,
)
from apps.api.workspace.reminders import (
    list_reminders_for_ticket,
    reminder_to_record,
    schedule_ticket_reminder,
    update_reminder_status,
)
from apps.api.workspace.schemas import (
    CatalogOverviewResponse,
    CsvImportCommitResponse,
    CsvImportPreviewRequest,
    CsvImportPreviewResponse,
    CustomerDetailResponse,
    OverviewDashboardResponse,
    ReminderRecord,
    ReminderStatus,
    ScheduleReminderRequest,
    UnmergeRequest,
)

router = APIRouter(prefix="/v1", tags=["module07-workspace"])


class UpdateReminderStatusRequest(BaseModel):
    """Pause, resume, or cancel a scheduled follow-up reminder."""

    status: ReminderStatus
    reason: str | None = None


@router.get("/dashboard/overview", response_model=OverviewDashboardResponse)
def get_dashboard_overview(
    principal: CurrentPrincipal,
    db: DbSession,
    bucket: Annotated[str | None, Query()] = None,
    owner_id: Annotated[uuid.UUID | None, Query()] = None,
    channel: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    as_of: Annotated[datetime | None, Query()] = None,
) -> OverviewDashboardResponse:
    """Return Overview bucket counts (new, waiting, overdue, awaiting_approval, closed) & queue."""
    return build_overview_dashboard(
        db,
        principal=principal,
        bucket=bucket,
        owner_id=owner_id,
        channel=channel,
        search=search,
        date_from=date_from,
        date_to=date_to,
        as_of=as_of,
    )


@router.get("/customers", response_model=list[CustomerDetailResponse])
def list_customers(
    principal: CurrentPrincipal,
    db: DbSession,
) -> list[CustomerDetailResponse]:
    """List verified customers with their linked/previous enquiries inside caller workspace."""
    return list_customers_for_workspace(db, principal=principal)


@router.get("/customers/{customer_id}", response_model=CustomerDetailResponse)
def read_customer(
    customer_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
) -> CustomerDetailResponse:
    """Return linked buyer contacts and enquiry history within caller role scope."""
    return get_customer_detail(db, customer_id=customer_id, principal=principal)


@router.post("/tickets/{ticket_id}/unmerge", response_model=TicketDetailResponse)
def unmerge_ticket_route(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    payload: Annotated[UnmergeRequest | None, Body()] = None,
) -> TicketDetailResponse:
    """Allow an authorized rep to undo a mistaken cross-channel ticket merge."""
    return TicketService(settings).unmerge_ticket(
        db,
        ticket_id=ticket_id,
        source_ticket_id=payload.source_ticket_id if payload else None,
        reason=payload.reason if payload else None,
        principal=principal,
        correlation_id=correlation_id,
    )


@router.get("/tickets/{ticket_id}/reminders", response_model=list[ReminderRecord])
def list_ticket_reminders(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[ReminderRecord]:
    """List follow-up reminders on a verified ticket."""
    TicketService(settings).get_ticket_detail(db, ticket_id=ticket_id, principal=principal)
    rows = list_reminders_for_ticket(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
    )
    return [reminder_to_record(r) for r in rows]


@router.post(
    "/tickets/{ticket_id}/reminders",
    response_model=ReminderRecord,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket_reminder(
    ticket_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
    payload: Annotated[ScheduleReminderRequest | None, Body()] = None,
) -> ReminderRecord:
    """Schedule a business-calendar follow-up reminder with suggested draft (no auto-send)."""
    req = payload or ScheduleReminderRequest()
    row = schedule_ticket_reminder(
        db,
        organisation_id=principal.organisation_id,
        ticket_id=ticket_id,
        principal=principal,
        quote_id=req.quote_id,
        business_days=req.business_days,
        reference_time=req.reference_time,
        custom_note=req.custom_note,
        correlation_id=correlation_id,
    )
    return reminder_to_record(row)


@router.patch("/reminders/{reminder_id}", response_model=ReminderRecord)
def patch_reminder(
    reminder_id: uuid.UUID,
    payload: UpdateReminderStatusRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> ReminderRecord:
    """Pause, resume, or manually cancel a follow-up reminder."""
    row = update_reminder_status(
        db,
        organisation_id=principal.organisation_id,
        reminder_id=reminder_id,
        principal=principal,
        new_status=payload.status,
        reason=payload.reason,
        correlation_id=correlation_id,
    )
    return reminder_to_record(row)


@router.get("/catalog/overview", response_model=CatalogOverviewResponse)
def read_catalog_overview(
    principal: CurrentPrincipal,
    db: DbSession,
) -> CatalogOverviewResponse:
    """Return full tenant catalog, stock timestamps, rate history & quantity break rules."""
    return get_catalog_overview(db, organisation_id=principal.organisation_id)


@router.post("/admin/products/import/preview", response_model=CsvImportPreviewResponse)
def preview_catalog_import(
    payload: CsvImportPreviewRequest,
    _admin: AdminPrincipal,
) -> CsvImportPreviewResponse:
    """Validate uploaded CSV catalog rows cleanly before committing changes (Admin only)."""
    return parse_and_validate_catalog_csv(payload.csv_content)


@router.post(
    "/admin/products/import/commit",
    response_model=CsvImportCommitResponse,
    status_code=status.HTTP_201_CREATED,
)
def commit_catalog_import(
    payload: CsvImportPreviewRequest,
    admin: AdminPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> CsvImportCommitResponse:
    """Commit validated CSV catalogue products, inventory snapshots, and rates (Admin only)."""
    return commit_catalog_csv(
        db,
        csv_content=payload.csv_content,
        admin=admin,
        correlation_id=correlation_id,
    )
