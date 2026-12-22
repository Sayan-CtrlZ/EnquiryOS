"""Module 07 Overview dashboard metrics, filtering & Customer history service."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

from db.models import Customer, Membership, Organisation, Quote, Reminder, Ticket, User
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.enquiries.deadline import get_zoneinfo
from apps.api.enquiries.errors import ForbiddenError, NotFoundError
from apps.api.enquiries.ticket_schemas import TicketStage
from apps.api.workspace.schemas import (
    AssigneeOption,
    CustomerDetailResponse,
    CustomerEnquiryLink,
    OverviewCounts,
    OverviewDashboardResponse,
    OverviewTicketRow,
    QueueBucket,
)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _compute_overdue_info(
    ticket: Ticket,
    *,
    active_quote: Quote | None,
    org_tz: ZoneInfo,
    now_utc: datetime,
    reminder_delay_days: int,
) -> tuple[bool, str | None]:
    if ticket.stage == "closed":
        return False, None

    today_local = now_utc.astimezone(org_tz).date()
    if ticket.due_date is not None and ticket.due_date < today_local:
        days_past = (today_local - ticket.due_date).days
        return True, (
            f"Target deadline passed {days_past} day(s) ago ({ticket.due_date.isoformat()})"
        )

    if ticket.stage == "sent" and active_quote is not None and active_quote.sent_at is not None:
        sent_utc = _as_utc(active_quote.sent_at)
        stale_cutoff = sent_utc + timedelta(days=max(1, reminder_delay_days))
        if now_utc >= stale_cutoff:
            return True, f"Sent quote awaiting buyer reply since {sent_utc.date().isoformat()}"

    return False, None


def _classify_queue_bucket(ticket: Ticket, *, is_overdue: bool) -> QueueBucket:
    if ticket.stage == "closed":
        return "closed"
    if is_overdue:
        return "overdue"
    if ticket.stage in {"in_review", "approved"}:
        return "awaiting_approval"
    if ticket.stage == "new":
        return "new"
    # clarifying, ready (awaiting staff action/quote), or sent awaiting buyer reply
    return "waiting"


def build_overview_dashboard(
    session: Session,
    *,
    principal: AuthPrincipal,
    bucket: str | None = None,
    owner_id: uuid.UUID | None = None,
    channel: str | None = None,
    search: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    as_of: datetime | None = None,
) -> OverviewDashboardResponse:
    """Compute real-time Overview counts and filtered daily work queue strictly within tenant."""
    org_id = principal.organisation_id
    bind_postgres_tenant_context(session, org_id)

    org = session.get(Organisation, org_id)
    tz_name = org.default_timezone if org is not None else "Asia/Dubai"
    reminder_delay = org.reminder_delay_business_days if org is not None else 2
    org_tz = get_zoneinfo(tz_name)
    now_utc = _as_utc(as_of) if as_of is not None else datetime.now(UTC)

    stmt = (
        select(Ticket)
        .where(Ticket.organisation_id == org_id)
        .options(selectinload(Ticket.messages), selectinload(Ticket.quotes))
        .order_by(desc(Ticket.updated_at))
    )
    if principal.role == "sales_rep":
        stmt = stmt.where(Ticket.owner_id == principal.user_id)

    tickets = session.scalars(stmt).all()

    users_by_id: dict[uuid.UUID, User] = {
        u.id: u for u in session.scalars(select(User).where(User.organisation_id == org_id))
    }
    staff_rows = session.execute(
        select(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .where(
            Membership.organisation_id == org_id,
            Membership.is_active.is_(True),
            User.is_active.is_(True),
        )
        .order_by(User.full_name)
    ).all()
    assignees = [
        AssigneeOption(id=u.id, full_name=u.full_name, role=m.role) for u, m in staff_rows
    ]

    customers_by_id: dict[uuid.UUID, Customer] = {
        c.id: c
        for c in session.scalars(select(Customer).where(Customer.organisation_id == org_id))
    }

    reminders_by_ticket: dict[uuid.UUID, list[Reminder]] = {}
    for rem in session.scalars(
        select(Reminder)
        .where(
            Reminder.organisation_id == org_id,
            Reminder.status.in_(("scheduled", "paused", "ready_for_review")),
        )
        .order_by(Reminder.due_at.asc())
    ):
        reminders_by_ticket.setdefault(rem.ticket_id, []).append(rem)

    all_channels: set[str] = set()
    rows_pre_bucket: list[OverviewTicketRow] = []

    q_lower = search.strip().lower() if search and search.strip() else None

    for t in tickets:
        owner = users_by_id.get(t.owner_id) if t.owner_id else None
        customer = customers_by_id.get(t.customer_id) if t.customer_id else None
        latest_msg = t.messages[-1] if t.messages else None
        t_channel = latest_msg.channel if latest_msg else None
        if t_channel:
            all_channels.add(t_channel)

        if owner_id is not None and t.owner_id != owner_id:
            continue
        if channel and channel != "all" and t_channel != channel:
            continue

        t_local_date = _as_utc(t.created_at).astimezone(org_tz).date()
        if date_from is not None and t_local_date < date_from:
            continue
        if date_to is not None and t_local_date > date_to:
            continue

        customer_label = (
            (customer.display_name or customer.email or customer.external_id) if customer else None
        )
        if q_lower:
            haystack = " ".join(
                part
                for part in (
                    str(t.id),
                    t.product,
                    t.colour,
                    t.material,
                    t.destination,
                    t.thread_reference,
                    customer_label,
                    owner.full_name if owner else None,
                    t.next_action,
                )
                if part
            ).lower()
            if q_lower not in haystack:
                continue

        active_quote = next((q for q in reversed(t.quotes) if q.is_valid), None)
        is_overdue, overdue_reason = _compute_overdue_info(
            t,
            active_quote=active_quote,
            org_tz=org_tz,
            now_utc=now_utc,
            reminder_delay_days=reminder_delay,
        )
        q_bucket = _classify_queue_bucket(t, is_overdue=is_overdue)
        t_rems = reminders_by_ticket.get(t.id, [])
        age_hrs = max(0, int((now_utc - _as_utc(t.created_at)).total_seconds() // 3600))

        rows_pre_bucket.append(
            OverviewTicketRow(
                id=t.id,
                stage=cast(TicketStage, t.stage),
                queue_bucket=q_bucket,
                owner_id=t.owner_id,
                owner_name=owner.full_name if owner else None,
                customer_id=t.customer_id,
                customer_name=customer_label,
                channel=t_channel,
                thread_reference=t.thread_reference,
                product=t.product,
                requested_total_units=t.requested_total_units,
                next_action=t.next_action,
                due_date=t.due_date,
                is_overdue=is_overdue,
                overdue_reason=overdue_reason,
                age_hours=age_hrs,
                revision=t.revision,
                active_quote_subtotal=active_quote.goods_subtotal if active_quote else None,
                active_quote_currency=active_quote.currency if active_quote else None,
                active_reminder_count=len(t_rems),
                next_reminder_at=t_rems[0].due_at if t_rems else None,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )

    counts = OverviewCounts(
        new=sum(1 for r in rows_pre_bucket if r.queue_bucket == "new"),
        waiting=sum(1 for r in rows_pre_bucket if r.queue_bucket == "waiting"),
        overdue=sum(1 for r in rows_pre_bucket if r.queue_bucket == "overdue"),
        awaiting_approval=sum(1 for r in rows_pre_bucket if r.queue_bucket == "awaiting_approval"),
        closed=sum(1 for r in rows_pre_bucket if r.queue_bucket == "closed"),
        total=len(rows_pre_bucket),
    )

    if bucket and bucket != "all":
        filtered_items = [r for r in rows_pre_bucket if r.queue_bucket == bucket]
    else:
        filtered_items = rows_pre_bucket

    return OverviewDashboardResponse(
        counts=counts,
        items=filtered_items,
        assignees=assignees,
        channels=sorted(all_channels),
        as_of=now_utc,
    )


def list_customers_for_workspace(
    session: Session,
    *,
    principal: AuthPrincipal,
) -> list[CustomerDetailResponse]:
    """List verified customers with their linked/previous enquiries inside tenant scope."""
    org_id = principal.organisation_id
    bind_postgres_tenant_context(session, org_id)

    customers = list(
        session.scalars(
            select(Customer)
            .where(Customer.organisation_id == org_id)
            .order_by(desc(Customer.created_at))
        ).all()
    )
    t_stmt = (
        select(Ticket)
        .where(Ticket.organisation_id == org_id)
        .order_by(desc(Ticket.updated_at))
    )
    if principal.role == "sales_rep":
        t_stmt = t_stmt.where(Ticket.owner_id == principal.user_id)
    tickets = session.scalars(t_stmt).all()

    by_customer: dict[uuid.UUID, list[CustomerEnquiryLink]] = {}
    for t in tickets:
        if t.customer_id is not None:
            by_customer.setdefault(t.customer_id, []).append(
                CustomerEnquiryLink(
                    id=t.id,
                    stage=cast(TicketStage, t.stage),
                    product=t.product,
                    requested_total_units=t.requested_total_units,
                    due_date=t.due_date,
                    merged_into_ticket_id=t.merged_into_ticket_id,
                    updated_at=t.updated_at,
                )
            )

    result: list[CustomerDetailResponse] = []
    for c in customers:
        links = by_customer.get(c.id, [])
        if principal.role == "sales_rep" and not links:
            continue
        result.append(
            CustomerDetailResponse(
                id=c.id,
                channel=c.channel,
                external_id=c.external_id,
                display_name=c.display_name,
                email=c.email,
                phone=c.phone,
                created_at=c.created_at,
                enquiries=links,
            )
        )
    return result


def get_customer_detail(
    session: Session,
    *,
    customer_id: uuid.UUID,
    principal: AuthPrincipal,
) -> CustomerDetailResponse:
    """Return customer contact details and associated enquiries within caller permissions."""
    org_id = principal.organisation_id
    bind_postgres_tenant_context(session, org_id)
    customer = session.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.organisation_id == org_id)
    )
    if customer is None:
        raise NotFoundError(f"Customer {customer_id} not found.")

    t_stmt = (
        select(Ticket)
        .where(Ticket.organisation_id == org_id, Ticket.customer_id == customer.id)
        .order_by(desc(Ticket.updated_at))
    )
    tickets = list(session.scalars(t_stmt).all())
    if principal.role == "sales_rep":
        visible = [t for t in tickets if t.owner_id == principal.user_id]
        if tickets and not visible:
            raise ForbiddenError(
                "Sales representatives cannot inspect unassigned customer histories."
            )
        tickets = visible

    return CustomerDetailResponse(
        id=customer.id,
        channel=customer.channel,
        external_id=customer.external_id,
        display_name=customer.display_name,
        email=customer.email,
        phone=customer.phone,
        created_at=customer.created_at,
        enquiries=[
            CustomerEnquiryLink(
                id=t.id,
                stage=cast(TicketStage, t.stage),
                product=t.product,
                requested_total_units=t.requested_total_units,
                due_date=t.due_date,
                merged_into_ticket_id=t.merged_into_ticket_id,
                updated_at=t.updated_at,
            )
            for t in tickets
        ],
    )
