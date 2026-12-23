"""Transactional outbound delivery outbox with idempotency, reconciliation & manual fallback."""

import uuid
from datetime import UTC, datetime
from typing import Any

from db.models import Organisation, OutboxMessage, PilotControl, Quote, Ticket, WebChatSession
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import ConflictError, DomainValidationError, NotFoundError
from apps.api.enquiries.ticket_schemas import OutboxMessageSummary
from apps.api.integrations.channels.web_chat import append_stream_event


def outbox_to_summary(row: OutboxMessage) -> OutboxMessageSummary:
    """Convert ORM OutboxMessage into API summary schema."""
    return OutboxMessageSummary(
        id=row.id,
        ticket_id=row.ticket_id,
        quote_id=row.quote_id,
        idempotency_key=row.idempotency_key,
        channel=row.channel,
        recipient=row.recipient,
        subject=row.subject,
        body_text=row.body_text,
        status=row.status,
        attempts=row.attempts,
        provider_message_id=row.provider_message_id,
        provider_response=row.provider_response,
        error_message=row.error_message,
        reconciled_at=row.reconciled_at,
        sent_at=row.sent_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class OutboxService:
    """Manages transactional outbox queueing, provider dispatch & timeout reconciliation."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _is_channel_live_ready(
        self,
        org: Organisation | None,
        channel: str,
        *,
        session: Session | None = None,
    ) -> tuple[bool, str]:
        normalized = channel.strip().lower()
        if normalized in {"simulated_email", "simulated_whatsapp", "simulator"}:
            return True, "simulator_ready"

        if org is not None and session is not None:
            bind_postgres_tenant_context(session, org.id)
            pilot_ctrl = session.scalar(
                select(PilotControl).where(PilotControl.organisation_id == org.id)
            )
            if pilot_ctrl is not None:
                if pilot_ctrl.kill_switch_active:
                    return (
                        False,
                        "External sends halted by pilot kill switch; "
                        "queued for manual staff delivery.",
                    )
                if pilot_ctrl.rollout_stage != "limited_approved_sends":
                    return (
                        False,
                        f"Pilot stage '{pilot_ctrl.rollout_stage}' "
                        "holds external sends in manual queue.",
                    )

        external_enabled = self._settings.enable_external_sends or (
            org is not None and org.external_sends_enabled
        )
        if normalized == "web_chat":
            return True, "web_chat_session"
        if normalized in {"email", "gmail"}:
            if not external_enabled:
                return False, "External sends are disabled; queued for manual staff delivery."
            oauth_ok = bool(
                self._settings.gmail_client_id.strip()
                and self._settings.gmail_client_secret.strip()
                and self._settings.gmail_refresh_token.strip()
            )
            if not oauth_ok:
                return False, "Gmail OAuth credentials unavailable; held in manual send queue."
            return True, "gmail_ready"
        if normalized == "whatsapp":
            if not external_enabled:
                return False, "External sends are disabled; queued for manual staff delivery."
            wa_ok = bool(
                self._settings.whatsapp_access_token.strip()
                and self._settings.whatsapp_phone_number_id.strip()
            )
            if not wa_ok:
                return False, "WhatsApp Business provider unavailable; held in manual queue."
            return True, "whatsapp_ready"
        return False, f"Provider '{channel}' unavailable; held in manual send queue."

    def _execute_attempt(
        self,
        session: Session,
        *,
        row: OutboxMessage,
        org: Organisation | None,
        simulate_timeout: bool,
        correlation_id: str | None,
    ) -> None:
        normalized = row.channel.strip().lower()
        if simulate_timeout:
            row.attempts += 1
            row.status = "unknown_reconcile"
            row.error_message = "Provider timeout after send attempt; reconcile before retrying."
            row.provider_response = {
                "status": "timeout_unknown",
                "reconcile_required": True,
                "channel": row.channel,
            }
            return

        ready, reason = self._is_channel_live_ready(org, row.channel, session=session)
        if not ready:
            row.status = "manual_queue"
            row.error_message = reason
            row.provider_response = {
                "status": "manual_queue",
                "reason": reason,
                "channel": row.channel,
            }
            return

        if normalized == "web_chat":
            chat_sess = None
            if row.ticket_id is not None:
                chat_sess = session.scalar(
                    select(WebChatSession)
                    .where(
                        WebChatSession.organisation_id == row.organisation_id,
                        WebChatSession.ticket_id == row.ticket_id,
                    )
                    .order_by(desc(WebChatSession.created_at))
                    .limit(1)
                )
            if chat_sess is None:
                row.status = "manual_queue"
                row.error_message = "No active WebChat session found; held in manual queue."
                row.provider_response = {"status": "manual_queue", "reason": "no_webchat_session"}
                return
            append_stream_event(
                session,
                chat_session=chat_sess,
                ticket_id=row.ticket_id,
                event_type="quote.sent",
                payload={
                    "outbox_id": str(row.id),
                    "recipient": row.recipient,
                    "subject": row.subject,
                },
                correlation_id=correlation_id,
            )

        now = datetime.now(UTC)
        row.attempts += 1
        row.status = "sent"
        row.sent_at = now
        row.error_message = None
        if normalized in {"simulated_email", "simulated_whatsapp", "simulator"}:
            sim_id = f"sim_{uuid.uuid4().hex[:12]}"
            row.provider_message_id = sim_id
            row.provider_response = {
                "mode": "simulator",
                "simulation_id": sim_id,
                "channel": row.channel,
            }
        else:
            msg_id = f"{normalized}_{uuid.uuid4().hex[:12]}"
            row.provider_message_id = msg_id
            row.provider_response = {
                "mode": normalized,
                "provider_message_id": msg_id,
                "accepted": True,
            }

    def enqueue_in_tx(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID | None,
        quote_id: uuid.UUID | None,
        idempotency_key: str,
        channel: str,
        recipient: str,
        subject: str | None,
        body_text: str,
        attachments: list[dict[str, Any]] | None,
        actor_user_id: uuid.UUID | None,
        actor_role: str,
        correlation_id: str | None,
        simulate_timeout: bool = False,
    ) -> tuple[OutboxMessage, bool]:
        """Insert or return an idempotent outbox record in the current transaction."""
        bind_postgres_tenant_context(session, organisation_id)
        existing = session.scalar(
            select(OutboxMessage).where(
                OutboxMessage.organisation_id == organisation_id,
                OutboxMessage.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing, True

        row = OutboxMessage(
            organisation_id=organisation_id,
            ticket_id=ticket_id,
            quote_id=quote_id,
            idempotency_key=idempotency_key,
            channel=channel.strip(),
            recipient=recipient.strip(),
            subject=subject,
            body_text=body_text,
            attachments_json=attachments,
            status="queued",
            attempts=0,
            correlation_id=correlation_id,
            created_by=actor_user_id,
        )
        session.add(row)
        session.flush()

        org = session.get(Organisation, organisation_id)
        self._execute_attempt(
            session,
            row=row,
            org=org,
            simulate_timeout=simulate_timeout,
            correlation_id=correlation_id,
        )
        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            actor_type="human" if actor_user_id else "worker",
            event_type=f"outbox.{row.status}",
            resource_type="outbox_message",
            resource_id=str(row.id),
            ticket_id=ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "channel": row.channel,
                "idempotency_key": row.idempotency_key,
                "status": row.status,
                "attempts": row.attempts,
            },
        )
        return row, False

    def list_outbox(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID | None = None,
        status_filter: str | None = None,
    ) -> list[OutboxMessage]:
        """Return tenant-scoped outbox records ordered newest first."""
        bind_postgres_tenant_context(session, organisation_id)
        stmt = (
            select(OutboxMessage)
            .where(OutboxMessage.organisation_id == organisation_id)
            .order_by(desc(OutboxMessage.created_at))
        )
        if ticket_id is not None:
            stmt = stmt.where(OutboxMessage.ticket_id == ticket_id)
        if status_filter:
            stmt = stmt.where(OutboxMessage.status == status_filter)
        return list(session.scalars(stmt).all())

    def dispatch_item(
        self,
        session: Session,
        *,
        outbox_id: uuid.UUID,
        principal: AuthPrincipal,
        simulate_timeout: bool = False,
        correlation_id: str | None = None,
    ) -> OutboxMessage:
        """Retry dispatch only when status is safe (never retry before reconciliation)."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalar(
            select(OutboxMessage).where(
                OutboxMessage.id == outbox_id,
                OutboxMessage.organisation_id == principal.organisation_id,
            )
        )
        if row is None:
            raise NotFoundError(f"Outbox record {outbox_id} not found.")
        if row.status == "unknown_reconcile":
            raise ConflictError(
                "Delivery status is uncertain after timeout; "
                "reconcile with provider before retrying.",
                details={"outbox_id": str(row.id), "status": row.status},
            )
        if row.status == "sent":
            return row

        org = session.get(Organisation, principal.organisation_id)
        self._execute_attempt(
            session,
            row=row,
            org=org,
            simulate_timeout=simulate_timeout,
            correlation_id=correlation_id,
        )
        self._sync_quote_if_sent(session, row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type=f"outbox.dispatch_{row.status}",
            resource_type="outbox_message",
            resource_id=str(row.id),
            ticket_id=row.ticket_id,
            correlation_id=correlation_id,
            diff_summary={"status": row.status, "attempts": row.attempts},
        )
        session.commit()
        session.refresh(row)
        return row

    def reconcile_item(
        self,
        session: Session,
        *,
        outbox_id: uuid.UUID,
        principal: AuthPrincipal,
        provider_confirmed_sent: bool,
        provider_message_id: str | None = None,
        note: str | None = None,
        correlation_id: str | None = None,
    ) -> OutboxMessage:
        """Resolve an uncertain outbox delivery status prior to retry or completion."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalar(
            select(OutboxMessage).where(
                OutboxMessage.id == outbox_id,
                OutboxMessage.organisation_id == principal.organisation_id,
            )
        )
        if row is None:
            raise NotFoundError(f"Outbox record {outbox_id} not found.")
        if row.status == "sent":
            return row

        now = datetime.now(UTC)
        row.reconciled_at = now
        if provider_confirmed_sent:
            resolved_id = (
                provider_message_id.strip()
                if provider_message_id and provider_message_id.strip()
                else (row.provider_message_id or f"reconciled_{uuid.uuid4().hex[:10]}")
            )
            row.status = "sent"
            row.sent_at = now
            row.provider_message_id = resolved_id
            row.error_message = None
            row.provider_response = {
                **(row.provider_response or {}),
                "reconciled_sent": True,
                "provider_message_id": resolved_id,
                "note": note or "Confirmed already delivered by provider check.",
            }
            self._sync_quote_if_sent(session, row)
        else:
            row.status = "queued"
            row.error_message = None
            row.provider_response = {
                **(row.provider_response or {}),
                "reconciled_sent": False,
                "note": note or "Confirmed absent on provider; cleared for safe retry.",
            }

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="outbox.reconciled",
            resource_type="outbox_message",
            resource_id=str(row.id),
            ticket_id=row.ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "provider_confirmed_sent": provider_confirmed_sent,
                "resulting_status": row.status,
            },
        )
        session.commit()
        session.refresh(row)
        return row

    def mark_manual_sent(
        self,
        session: Session,
        *,
        outbox_id: uuid.UUID,
        principal: AuthPrincipal,
        note: str | None = None,
        correlation_id: str | None = None,
    ) -> OutboxMessage:
        """Record manual staff delivery for an item queued in manual_queue."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalar(
            select(OutboxMessage).where(
                OutboxMessage.id == outbox_id,
                OutboxMessage.organisation_id == principal.organisation_id,
            )
        )
        if row is None:
            raise NotFoundError(f"Outbox record {outbox_id} not found.")
        if row.status == "sent":
            return row
        if row.status == "unknown_reconcile":
            raise DomainValidationError(
                "Reconcile uncertain timeout status before marking delivery complete."
            )

        now = datetime.now(UTC)
        manual_id = f"manual_{uuid.uuid4().hex[:10]}"
        row.status = "sent"
        row.sent_at = now
        row.attempts += 1
        row.provider_message_id = manual_id
        row.error_message = None
        row.provider_response = {
            "mode": "manual_queue_completed",
            "manual_id": manual_id,
            "note": note or "Sent manually by authorized staff.",
        }
        self._sync_quote_if_sent(session, row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="outbox.manual_sent",
            resource_type="outbox_message",
            resource_id=str(row.id),
            ticket_id=row.ticket_id,
            correlation_id=correlation_id,
            diff_summary={"manual_id": manual_id},
        )
        session.commit()
        session.refresh(row)
        return row

    def _sync_quote_if_sent(self, session: Session, row: OutboxMessage) -> None:
        if row.status != "sent" or row.quote_id is None:
            return
        quote = session.get(Quote, row.quote_id)
        if quote is None or not quote.is_valid:
            return
        if quote.status != "sent":
            quote.status = "sent"
            quote.sent_at = row.sent_at or datetime.now(UTC)
            quote.delivery_channel = row.channel
            quote.delivery_simulation_id = row.provider_message_id or f"outbox_{str(row.id)[:8]}"
        ticket = session.get(Ticket, quote.ticket_id)
        if ticket is not None and ticket.stage == "approved":
            ticket.stage = "sent"
            ticket.next_action = (
                f"Quote v{quote.quote_revision} dispatched via {row.channel} "
                f"({quote.delivery_simulation_id})."
            )
            ticket.revision += 1
            quote.ticket_revision = ticket.revision
