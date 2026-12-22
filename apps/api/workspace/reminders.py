"""Business-calendar follow-up reminders with auto-cancel on reply, opt-out & close."""

import re
import uuid
from datetime import UTC, datetime, time, timedelta
from typing import cast
from zoneinfo import ZoneInfo

from db.models import Organisation, Quote, Reminder, Ticket
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.enquiries.deadline import get_zoneinfo
from apps.api.enquiries.errors import DomainValidationError, ForbiddenError, NotFoundError
from apps.api.workspace.schemas import ReminderRecord, ReminderStatus

DEFAULT_WORKING_DAYS: tuple[int, ...] = (0, 1, 2, 3, 4)  # Mon..Fri ISO weekday (0=Mon..6=Sun)

_OPT_OUT_RE = re.compile(
    r"\b(?:opt[- ]?out|unsubscribe|stop\s+reminders?|stop\s+follow[- ]?ups?|"
    r"do\s+not\s+(?:email|contact|message|follow\s+up)|no\s+more\s+messages)\b",
    re.IGNORECASE,
)


def detect_reminder_opt_out(text: str) -> bool:
    """Detect explicit buyer opt-out phrases so scheduled follow-ups cancel cleanly."""
    return bool(_OPT_OUT_RE.search(text))


def compute_business_due_at(
    start_dt: datetime,
    *,
    business_days: int = 2,
    timezone_name: str = "Asia/Dubai",
    working_days: list[int] | tuple[int, ...] | None = None,
) -> datetime:
    """Advance N business days in org timezone using its working calendar and return UTC."""
    if business_days < 1:
        raise DomainValidationError("business_days delay must be at least 1.")

    allowed_weekdays = {
        d for d in (working_days if working_days else DEFAULT_WORKING_DAYS) if 0 <= d <= 6
    }
    if not allowed_weekdays:
        allowed_weekdays = set(DEFAULT_WORKING_DAYS)

    tz: ZoneInfo = get_zoneinfo(timezone_name)
    utc_start = (
        start_dt.replace(tzinfo=UTC) if start_dt.tzinfo is None else start_dt.astimezone(UTC)
    )
    local_dt = utc_start.astimezone(tz)

    current_date = local_dt.date()
    added = 0
    while added < business_days:
        current_date += timedelta(days=1)
        if current_date.weekday() in allowed_weekdays:
            added += 1

    # Keep local time inside 09:00..18:00 business hours for respectful scheduling
    local_t = local_dt.time()
    if local_t < time(9, 0) or local_t > time(18, 0):
        target_time = time(9, 0)
    else:
        target_time = local_t.replace(tzinfo=None)

    due_local = datetime.combine(current_date, target_time, tzinfo=tz)
    return due_local.astimezone(UTC)


def reminder_to_record(row: Reminder) -> ReminderRecord:
    """Convert ORM Reminder into response schema."""
    return ReminderRecord(
        id=row.id,
        ticket_id=row.ticket_id,
        quote_id=row.quote_id,
        status=cast(ReminderStatus, row.status),
        due_at=row.due_at,
        business_days_delay=row.business_days_delay,
        suggested_reply=row.suggested_reply,
        cancel_reason=row.cancel_reason,
        cancelled_at=row.cancelled_at,
        buyer_opted_out=row.buyer_opted_out,
        created_at=row.created_at,
    )


def _build_suggested_followup_reply(
    ticket: Ticket, quote: Quote | None, custom_note: str | None
) -> str:
    product_label = ticket.product or "your garment enquiry"
    if quote is not None:
        quote_bit = (
            f"Quotation v{quote.quote_revision} ({quote.currency} {quote.goods_subtotal:.2f}"
            + (f" for {quote.matched_sku}" if quote.matched_sku else "")
            + ")"
        )
    else:
        quote_bit = product_label
    note_bit = f" Note: {custom_note.strip()}" if custom_note and custom_note.strip() else ""
    return (
        f"Hello, following up on {quote_bit} for {product_label}. "
        "Please let us know if you need any specification adjustments, stock confirmation, "
        "or shipping options before we reserve production capacity."
        f"{note_bit} [Draft for staff review — auto-send disabled]"
    )


def schedule_ticket_reminder(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID,
    principal: AuthPrincipal,
    quote_id: uuid.UUID | None = None,
    business_days: int | None = None,
    reference_time: datetime | None = None,
    custom_note: str | None = None,
    correlation_id: str | None = None,
) -> Reminder:
    """Schedule a non-auto-sending follow-up reminder using the business timezone & calendar."""
    bind_postgres_tenant_context(session, organisation_id)
    ticket = session.scalar(
        select(Ticket).where(Ticket.id == ticket_id, Ticket.organisation_id == organisation_id)
    )
    if ticket is None:
        raise NotFoundError(f"Ticket {ticket_id} not found.")
    if principal.role == "sales_rep" and ticket.owner_id != principal.user_id:
        raise ForbiddenError(
            "Sales representatives can only schedule reminders on assigned tickets."
        )
    if ticket.stage == "closed":
        raise DomainValidationError("Cannot schedule a follow-up reminder on a closed ticket.")

    prior_opt_out = session.scalar(
        select(Reminder.id)
        .where(
            Reminder.organisation_id == organisation_id,
            Reminder.ticket_id == ticket_id,
            Reminder.buyer_opted_out.is_(True),
        )
        .limit(1)
    )
    if prior_opt_out is not None:
        raise DomainValidationError(
            "Buyer has opted out of reminders on this enquiry; manual contact only."
        )

    org = session.get(Organisation, organisation_id)
    delay_days = (
        business_days
        if business_days is not None
        else (org.reminder_delay_business_days if org is not None else 2)
    )
    tz_name = org.default_timezone if org is not None else "Asia/Dubai"
    working_days = org.working_days_json if org is not None else list(DEFAULT_WORKING_DAYS)

    quote: Quote | None = None
    if quote_id is not None:
        quote = session.scalar(
            select(Quote).where(
                Quote.id == quote_id,
                Quote.ticket_id == ticket_id,
                Quote.organisation_id == organisation_id,
            )
        )
        if quote is None:
            raise NotFoundError(f"Quote {quote_id} not found for ticket.")
    else:
        quote = session.scalar(
            select(Quote)
            .where(
                Quote.ticket_id == ticket_id,
                Quote.organisation_id == organisation_id,
                Quote.is_valid.is_(True),
            )
            .order_by(desc(Quote.quote_revision))
            .limit(1)
        )

    ref_dt = reference_time or datetime.now(UTC)
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=UTC)

    due_at = compute_business_due_at(
        ref_dt,
        business_days=delay_days,
        timezone_name=tz_name,
        working_days=working_days,
    )

    reminder = Reminder(
        organisation_id=organisation_id,
        ticket_id=ticket_id,
        quote_id=quote.id if quote else None,
        created_by=principal.user_id,
        status="scheduled",
        due_at=due_at,
        business_days_delay=delay_days,
        suggested_reply=_build_suggested_followup_reply(ticket, quote, custom_note),
        buyer_opted_out=False,
    )
    session.add(reminder)
    session.flush()

    record_audit_event(
        session,
        organisation_id=organisation_id,
        actor_user_id=principal.user_id,
        actor_role=principal.role,
        actor_type="human",
        event_type="reminder.scheduled",
        resource_type="reminder",
        resource_id=str(reminder.id),
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        diff_summary={
            "business_days_delay": delay_days,
            "timezone": tz_name,
            "due_at": due_at.isoformat(),
            "auto_send_reminders": False,
        },
    )
    session.commit()
    session.refresh(reminder)
    return reminder


def update_reminder_status(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    reminder_id: uuid.UUID,
    principal: AuthPrincipal,
    new_status: ReminderStatus,
    reason: str | None = None,
    correlation_id: str | None = None,
) -> Reminder:
    """Pause, resume, or cancel a single reminder with ticket ownership enforcement."""
    bind_postgres_tenant_context(session, organisation_id)
    reminder = session.scalar(
        select(Reminder).where(
            Reminder.id == reminder_id,
            Reminder.organisation_id == organisation_id,
        )
    )
    if reminder is None:
        raise NotFoundError(f"Reminder {reminder_id} not found.")

    ticket = session.get(Ticket, reminder.ticket_id)
    if (
        ticket is not None
        and principal.role == "sales_rep"
        and ticket.owner_id != principal.user_id
    ):
        raise ForbiddenError("Sales representatives can only manage reminders on assigned tickets.")

    prev = reminder.status
    reminder.status = new_status
    if new_status in {"cancelled", "dismissed"}:
        reminder.cancelled_at = datetime.now(UTC)
        reminder.cancel_reason = (reason or f"Updated to {new_status} by staff").strip()
    else:
        reminder.cancel_reason = reason

    record_audit_event(
        session,
        organisation_id=organisation_id,
        actor_user_id=principal.user_id,
        actor_role=principal.role,
        actor_type="human",
        event_type=f"reminder.{new_status}",
        resource_type="reminder",
        resource_id=str(reminder.id),
        ticket_id=reminder.ticket_id,
        correlation_id=correlation_id,
        diff_summary={
            "from_status": prev,
            "to_status": new_status,
            "reason": reminder.cancel_reason,
        },
    )
    session.commit()
    session.refresh(reminder)
    return reminder


def cancel_active_reminders_for_ticket(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID,
    reason: str,
    buyer_opted_out: bool = False,
    actor_user_id: uuid.UUID | None = None,
    actor_role: str = "worker",
    correlation_id: str | None = None,
) -> int:
    """Auto-cancel any active follow-up reminders when buyer replies, opts out, or ticket closes."""
    active_rows = list(
        session.scalars(
            select(Reminder).where(
                Reminder.organisation_id == organisation_id,
                Reminder.ticket_id == ticket_id,
                Reminder.status.in_(("scheduled", "paused", "ready_for_review")),
            )
        ).all()
    )
    if not active_rows:
        return 0

    now = datetime.now(UTC)
    for row in active_rows:
        row.status = "cancelled"
        row.cancel_reason = reason[:200]
        row.cancelled_at = now
        if buyer_opted_out:
            row.buyer_opted_out = True

    record_audit_event(
        session,
        organisation_id=organisation_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        actor_type="human" if actor_user_id else "worker",
        event_type="reminder.auto_cancelled",
        resource_type="ticket",
        resource_id=str(ticket_id),
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        diff_summary={
            "cancelled_count": len(active_rows),
            "reason": reason,
            "buyer_opted_out": buyer_opted_out,
        },
    )
    return len(active_rows)


def list_reminders_for_ticket(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    ticket_id: uuid.UUID,
) -> list[Reminder]:
    """List reminders attached to a verified ticket newest first."""
    return list(
        session.scalars(
            select(Reminder)
            .where(
                Reminder.organisation_id == organisation_id,
                Reminder.ticket_id == ticket_id,
            )
            .order_by(desc(Reminder.created_at))
        ).all()
    )
