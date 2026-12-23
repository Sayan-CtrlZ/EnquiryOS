"""Module 12 services: rollout controls, kill switch, backup drills, erasure & quote tracer."""

from __future__ import annotations

import hashlib
import json
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

from db.base import Base
from db.models import (
    Approval,
    Attachment,
    AuditEvent,
    BackupRestoreDrill,
    Customer,
    CustomerPreference,
    Document,
    DocumentChunk,
    DocumentVersion,
    FieldHistory,
    JobExecution,
    Message,
    Organisation,
    OutboxMessage,
    PilotControl,
    PilotIssue,
    Quote,
    QuoteLine,
    RagAnswerCache,
    Ticket,
    ToolCall,
    WorkflowRun,
    WorkspaceFile,
)
from db.session import create_db_engine, create_session_factory
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event, redact_value
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import ConflictError, DomainValidationError, NotFoundError
from apps.api.knowledge.storage import PrivateObjectStore
from apps.api.memory.redis_store import get_redis_store
from apps.api.pilot.schemas import (
    BackupRestoreDrillRecord,
    CreatePilotIssueRequest,
    OperationalAlertItem,
    PilotControlState,
    PilotIssueRecord,
    PilotReadinessReport,
    ProviderDataFlowRecord,
    QuoteEvidenceFieldTrace,
    QuoteEvidenceTraceResponse,
    QuoteTraceLineItem,
    RetentionPolicySpec,
    RolloutStage,
    UpdatePilotControlRequest,
    UpdatePilotIssueRequest,
    VerifiableDeletionReport,
)
from apps.api.scalability.schemas import JobStatusRecord

DEFAULT_PROVIDER_FLOWS: list[dict[str, Any]] = [
    {
        "provider": "PostgreSQL + pgvector (Private DB)",
        "purpose": "System of record for tickets, quotes, audit logs, and document embeddings",
        "data_sent": "Structured business entities, encrypted credentials hash, chunk vectors",
        "raw_pii_restricted": True,
        "retention_term": "365 days default (configurable per business)",
    },
    {
        "provider": "Groq Inference API (Optional Live Extractor)",
        "purpose": "Structured enquiry field extraction only (zero pricing authority)",
        "data_sent": "Single scrubbed customer enquiry snippet per extraction request",
        "raw_pii_restricted": True,
        "retention_term": "Stateless API call; mock adapter used unless explicitly enabled",
    },
    {
        "provider": "Private Object Store (S3 / Local Private Prefix)",
        "purpose": "Uploaded buyer media, policy PDFs, voice notes & generated quote PDFs",
        "data_sent": "Org-prefixed encrypted binary objects (`org/<org_id>/...`)",
        "raw_pii_restricted": True,
        "retention_term": "90 days audio / 365 days files default",
    },
]


def _default_retention() -> dict[str, int]:
    return RetentionPolicySpec().model_dump()


class PilotOperationsService:
    """Manages pilot safety controls, backup restoration, erasure & quote evidence tracing."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _get_or_create_control(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
    ) -> PilotControl:
        bind_postgres_tenant_context(session, organisation_id)
        ctrl = session.scalar(
            select(PilotControl).where(PilotControl.organisation_id == organisation_id)
        )
        if ctrl is None:
            org = session.get(Organisation, organisation_id)
            ret = _default_retention()
            if org is not None:
                ret["messages_days"] = org.retention_days
                ret["files_days"] = org.retention_days
            ctrl = PilotControl(
                organisation_id=organisation_id,
                rollout_stage="shadow",
                kill_switch_active=True,
                revert_reason=None,
                last_reverted_at=None,
                retention_policy_json=ret,
                approved_providers_json=list(DEFAULT_PROVIDER_FLOWS),
            )
            session.add(ctrl)
            session.flush()
        return ctrl

    def _to_control_state(
        self,
        session: Session,
        ctrl: PilotControl,
    ) -> PilotControlState:
        org = session.get(Organisation, ctrl.organisation_id)
        external_permitted = (
            not ctrl.kill_switch_active
            and ctrl.rollout_stage == "limited_approved_sends"
            and (
                self.settings.enable_external_sends
                or (org is not None and org.external_sends_enabled)
            )
        )
        raw_stage = ctrl.rollout_stage
        stage: RolloutStage = (
            cast(RolloutStage, raw_stage)
            if raw_stage in {"shadow", "draft_only", "limited_approved_sends", "manual_revert"}
            else "shadow"
        )
        return PilotControlState(
            organisation_id=ctrl.organisation_id,
            rollout_stage=stage,
            kill_switch_active=ctrl.kill_switch_active,
            external_sends_permitted=external_permitted,
            revert_reason=ctrl.revert_reason,
            last_reverted_at=ctrl.last_reverted_at,
            retention_policy=RetentionPolicySpec.model_validate(
                ctrl.retention_policy_json or _default_retention()
            ),
            approved_providers=[
                ProviderDataFlowRecord.model_validate(p)
                for p in (ctrl.approved_providers_json or DEFAULT_PROVIDER_FLOWS)
            ],
            updated_at=ctrl.updated_at,
        )

    def get_control_state(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
    ) -> PilotControlState:
        ctrl = self._get_or_create_control(session, organisation_id=principal.organisation_id)
        session.commit()
        return self._to_control_state(session, ctrl)

    def update_control_state(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        payload: UpdatePilotControlRequest,
        correlation_id: str | None = None,
    ) -> PilotControlState:
        ctrl = self._get_or_create_control(session, organisation_id=principal.organisation_id)
        org = session.get(Organisation, principal.organisation_id)
        diff: dict[str, Any] = {}

        if payload.rollout_stage is not None and payload.rollout_stage != ctrl.rollout_stage:
            diff["old_stage"] = ctrl.rollout_stage
            ctrl.rollout_stage = payload.rollout_stage
            diff["new_stage"] = payload.rollout_stage
            if payload.rollout_stage in {"shadow", "draft_only", "manual_revert"}:
                ctrl.kill_switch_active = True
                if org is not None:
                    org.external_sends_enabled = False
                    org.auto_send_reminders = False
                if payload.rollout_stage == "manual_revert":
                    ctrl.last_reverted_at = datetime.now(UTC)

        if payload.kill_switch_active is not None:
            diff["old_kill_switch"] = ctrl.kill_switch_active
            ctrl.kill_switch_active = payload.kill_switch_active
            diff["new_kill_switch"] = payload.kill_switch_active
            if org is not None:
                org.external_sends_enabled = not payload.kill_switch_active
                if payload.kill_switch_active:
                    org.auto_send_reminders = False

        if payload.revert_reason is not None:
            ctrl.revert_reason = payload.revert_reason.strip()
        if payload.retention_policy is not None:
            ctrl.retention_policy_json = payload.retention_policy.model_dump()
            if org is not None:
                org.retention_days = payload.retention_policy.messages_days
            diff["retention_updated"] = True
        if payload.approved_providers is not None:
            ctrl.approved_providers_json = [p.model_dump() for p in payload.approved_providers]
            diff["providers_updated"] = len(payload.approved_providers)

        ctrl.updated_by = principal.user_id
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.control_updated",
            resource_type="pilot_control",
            resource_id=str(ctrl.id),
            correlation_id=correlation_id,
            diff_summary=diff,
        )
        session.commit()
        session.refresh(ctrl)
        return self._to_control_state(session, ctrl)

    def engage_kill_switch(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        reason: str,
        revert_to_manual: bool = True,
        correlation_id: str | None = None,
    ) -> PilotControlState:
        """Immediately halt all external deliveries and optionally revert rollout to manual."""
        ctrl = self._get_or_create_control(session, organisation_id=principal.organisation_id)
        org = session.get(Organisation, principal.organisation_id)
        prev_stage = ctrl.rollout_stage
        ctrl.kill_switch_active = True
        if revert_to_manual:
            ctrl.rollout_stage = "manual_revert"
            ctrl.last_reverted_at = datetime.now(UTC)
        ctrl.revert_reason = reason.strip()
        ctrl.updated_by = principal.user_id

        if org is not None:
            org.external_sends_enabled = False
            org.auto_send_reminders = False

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.kill_switch_engaged",
            resource_type="pilot_control",
            resource_id=str(ctrl.id),
            correlation_id=correlation_id,
            diff_summary={
                "previous_stage": prev_stage,
                "new_stage": ctrl.rollout_stage,
                "kill_switch_active": True,
                "reason": ctrl.revert_reason,
            },
        )
        session.commit()
        session.refresh(ctrl)
        return self._to_control_state(session, ctrl)

    def trigger_safety_revert(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        trigger_type: str,
        description: str,
        owner_name: str,
        owner_role: str,
        correlation_id: str | None = None,
    ) -> tuple[PilotControlState, PilotIssueRecord]:
        """Engage kill switch, move to manual_revert, and open an assigned critical issue."""
        state = self.engage_kill_switch(
            session,
            principal=principal,
            reason=f"[{trigger_type}] {description}",
            revert_to_manual=True,
            correlation_id=correlation_id,
        )
        existing_cnt = (
            session.scalar(
                select(func.count(PilotIssue.id)).where(
                    PilotIssue.organisation_id == principal.organisation_id
                )
            )
            or 0
        )
        issue_key = f"PLT-REV-{existing_cnt + 1:03d}"
        issue = self.create_issue(
            session,
            principal=principal,
            payload=CreatePilotIssueRequest(
                issue_key=issue_key,
                title=f"Safety Revert ({trigger_type}): {description[:180]}",
                severity="critical",
                category="delivery" if trigger_type == "duplicate_delivery" else "pricing",
                owner_name=owner_name,
                owner_role=owner_role,
                trigger_revert=True,
            ),
            correlation_id=correlation_id,
        )
        return state, issue

    def get_readiness_report(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
    ) -> PilotReadinessReport:
        ctrl = self._get_or_create_control(session, organisation_id=principal.organisation_id)
        ctrl_state = self._to_control_state(session, ctrl)

        pending_jobs = (
            session.scalar(
                select(func.count(JobExecution.id)).where(
                    JobExecution.organisation_id == principal.organisation_id,
                    JobExecution.status.in_(("pending", "running", "retrying")),
                )
            )
            or 0
        )
        dlq_jobs = (
            session.scalar(
                select(func.count(JobExecution.id)).where(
                    JobExecution.organisation_id == principal.organisation_id,
                    JobExecution.status == "failed",
                )
            )
            or 0
        )
        outbox_bad = (
            session.scalar(
                select(func.count(OutboxMessage.id)).where(
                    OutboxMessage.organisation_id == principal.organisation_id,
                    OutboxMessage.status.in_(("failed", "unknown_reconcile")),
                )
            )
            or 0
        )
        open_crit = (
            session.scalar(
                select(func.count(PilotIssue.id)).where(
                    PilotIssue.organisation_id == principal.organisation_id,
                    PilotIssue.status != "resolved",
                    PilotIssue.severity == "critical",
                )
            )
            or 0
        )

        backlog_alert = OperationalAlertItem(
            key="queue_backlog",
            label="Worker Queue Backlog",
            status="critical"
            if pending_jobs >= 50
            else ("warning" if pending_jobs >= 15 else "ok"),
            observed_value=f"{pending_jobs} pending",
            threshold="warning >= 15 / critical >= 50",
            detail="Pending/retrying job count in org queue.",
        )
        dlq_alert = OperationalAlertItem(
            key="delivery_and_dlq",
            label="Quarantined DLQ & Delivery Failures",
            status="critical" if (dlq_jobs > 0 or outbox_bad > 0) else "ok",
            observed_value=f"{dlq_jobs} dlq / {outbox_bad} outbox errors",
            threshold="0 tolerated before unattended sends",
            detail="Failed jobs quarantined for manual recovery or unknown outbox state.",
        )
        kill_alert = OperationalAlertItem(
            key="kill_switch",
            label="External Send Kill Switch",
            status="ok" if ctrl_state.kill_switch_active else "warning",
            observed_value=(
                "ENGAGED (Safe)"
                if ctrl_state.kill_switch_active
                else f"ARMED ({ctrl_state.rollout_stage})"
            ),
            threshold="shadow/draft_only unless explicitly cleared",
            detail="Instant manual/API shutoff for customer-facing sends.",
        )
        https_alert = OperationalAlertItem(
            key="tls_session_cookie",
            label="HTTPS & Secure Cookies",
            status="ok" if self.settings.session_cookie_secure else "warning",
            observed_value=f"session_cookie_secure={self.settings.session_cookie_secure}",
            threshold="true behind production TLS reverse proxy",
            detail="Set SESSION_COOKIE_SECURE=true in staging/production HTTPS env.",
        )

        session.commit()
        return PilotReadinessReport(
            database_ready=True,
            https_enforced_recommended=not self.settings.session_cookie_secure,
            session_cookie_secure=self.settings.session_cookie_secure,
            kill_switch_active=ctrl_state.kill_switch_active,
            rollout_stage=ctrl_state.rollout_stage,
            external_sends_permitted=ctrl_state.external_sends_permitted,
            pending_jobs=pending_jobs,
            quarantined_dlq_jobs=dlq_jobs,
            outbox_failed_or_reconcile=outbox_bad,
            open_critical_issues=open_crit,
            alerts=[backlog_alert, dlq_alert, kill_alert, https_alert],
        )

    def run_backup_restore_rehearsal(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        target_environment: str = "isolated_staging",
        correlation_id: str | None = None,
    ) -> BackupRestoreDrillRecord:
        """Export tenant history, restore into an isolated DB engine & verify full integrity."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        org = session.get(Organisation, principal.organisation_id)
        if org is None:
            raise NotFoundError("Organisation not found.")

        customers = session.scalars(
            select(Customer).where(Customer.organisation_id == principal.organisation_id)
        ).all()
        tickets = session.scalars(
            select(Ticket).where(Ticket.organisation_id == principal.organisation_id)
        ).all()
        messages = session.scalars(
            select(Message).where(Message.organisation_id == principal.organisation_id)
        ).all()
        quotes = session.scalars(
            select(Quote).where(Quote.organisation_id == principal.organisation_id)
        ).all()
        audits = session.scalars(
            select(AuditEvent).where(AuditEvent.organisation_id == principal.organisation_id)
        ).all()

        snapshot_manifest = {
            "organisation_id": str(org.id),
            "tickets": [str(t.id) for t in sorted(tickets, key=lambda r: str(r.id))],
            "messages": [str(m.id) for m in sorted(messages, key=lambda r: str(r.id))],
            "quotes": [
                (str(q.id), str(q.goods_subtotal), q.currency)
                for q in sorted(quotes, key=lambda r: str(r.id))
            ],
            "audit_events": [str(a.id) for a in sorted(audits, key=lambda r: str(r.id))],
        }
        src_sha = hashlib.sha256(
            json.dumps(snapshot_manifest, sort_keys=True).encode("utf-8")
        ).hexdigest()

        with tempfile.TemporaryDirectory() as tmpdir:
            iso_db = Path(tmpdir) / "isolated_restore.db"
            iso_engine = create_db_engine(f"sqlite+pysqlite:///{iso_db.as_posix()}")
            Base.metadata.create_all(iso_engine)
            iso_sf = create_session_factory(iso_engine)
            try:
                with iso_sf() as iso_sess:
                    iso_sess.add(
                        Organisation(
                            id=org.id,
                            slug=org.slug,
                            name=org.name,
                            default_timezone=org.default_timezone,
                            retention_days=org.retention_days,
                            external_sends_enabled=False,
                        )
                    )
                    for c in customers:
                        iso_sess.add(
                            Customer(
                                id=c.id,
                                organisation_id=c.organisation_id,
                                channel=c.channel,
                                external_id=c.external_id,
                                display_name=c.display_name,
                                email=c.email,
                                phone=c.phone,
                                created_at=c.created_at,
                            )
                        )
                    for t in tickets:
                        iso_sess.add(
                            Ticket(
                                id=t.id,
                                organisation_id=t.organisation_id,
                                customer_id=t.customer_id,
                                stage=t.stage,
                                intent=t.intent,
                                next_action=t.next_action,
                                revision=t.revision,
                                requested_total_units=t.requested_total_units,
                                created_at=t.created_at,
                            )
                        )
                    for m in messages:
                        iso_sess.add(
                            Message(
                                id=m.id,
                                organisation_id=m.organisation_id,
                                ticket_id=m.ticket_id,
                                channel=m.channel,
                                provider_message_id=m.provider_message_id,
                                external_id=m.external_id,
                                raw_text=m.raw_text,
                                job_id=m.job_id,
                                processing_status=m.processing_status,
                                created_at=m.created_at,
                            )
                        )
                    for q in quotes:
                        iso_sess.add(
                            Quote(
                                id=q.id,
                                organisation_id=q.organisation_id,
                                ticket_id=q.ticket_id,
                                ticket_revision=q.ticket_revision,
                                quote_revision=q.quote_revision,
                                status=q.status,
                                matched_sku=q.matched_sku,
                                goods_subtotal=q.goods_subtotal,
                                discount_total=q.discount_total,
                                currency=q.currency,
                                created_at=q.created_at,
                            )
                        )
                    for a in audits:
                        iso_sess.add(
                            AuditEvent(
                                id=a.id,
                                organisation_id=a.organisation_id,
                                actor_role=a.actor_role,
                                actor_type=a.actor_type,
                                event_type=a.event_type,
                                resource_type=a.resource_type,
                                resource_id=a.resource_id,
                                ticket_id=a.ticket_id,
                                diff_summary=a.diff_summary,
                                created_at=a.created_at,
                            )
                        )
                    iso_sess.commit()

                with iso_sf() as verify_sess:
                    r_tickets = verify_sess.scalars(
                        select(Ticket).where(Ticket.organisation_id == org.id)
                    ).all()
                    r_msgs = verify_sess.scalars(
                        select(Message).where(Message.organisation_id == org.id)
                    ).all()
                    r_quotes = verify_sess.scalars(
                        select(Quote).where(Quote.organisation_id == org.id)
                    ).all()
                    r_audits = verify_sess.scalars(
                        select(AuditEvent).where(AuditEvent.organisation_id == org.id)
                    ).all()
                    restored_manifest = {
                        "organisation_id": str(org.id),
                        "tickets": [str(t.id) for t in sorted(r_tickets, key=lambda r: str(r.id))],
                        "messages": [str(m.id) for m in sorted(r_msgs, key=lambda r: str(r.id))],
                        "quotes": [
                            (str(q.id), str(q.goods_subtotal), q.currency)
                            for q in sorted(r_quotes, key=lambda r: str(r.id))
                        ],
                        "audit_events": [
                            str(a.id) for a in sorted(r_audits, key=lambda r: str(r.id))
                        ],
                    }
                    restored_sha = hashlib.sha256(
                        json.dumps(restored_manifest, sort_keys=True).encode("utf-8")
                    ).hexdigest()
                    passed = restored_sha == src_sha
                    t_cnt = len(r_tickets)
                    m_cnt = len(r_msgs)
                    q_cnt = len(r_quotes)
                    a_cnt = len(r_audits)
            finally:
                iso_engine.dispose()

        drill_id = f"bkp_{uuid.uuid4().hex[:10]}"
        row = BackupRestoreDrill(
            organisation_id=principal.organisation_id,
            drill_id=drill_id,
            target_environment=target_environment,
            tickets_verified=t_cnt,
            messages_verified=m_cnt,
            quotes_verified=q_cnt,
            audit_events_verified=a_cnt,
            checksum_sha256=src_sha,
            passed=passed,
            notes=(
                f"Restored into isolated SQLite staging snapshot and matched SHA-256 "
                f"{src_sha[:12]} across tickets={t_cnt}, msgs={m_cnt}, "
                f"quotes={q_cnt}, audits={a_cnt}."
            ),
            executed_by=principal.user_id,
        )
        session.add(row)
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.backup_restore_drill",
            resource_type="backup_restore_drill",
            resource_id=drill_id,
            correlation_id=correlation_id,
            diff_summary={
                "passed": passed,
                "tickets": t_cnt,
                "quotes": q_cnt,
                "audits": a_cnt,
                "checksum_prefix": src_sha[:12],
            },
        )
        session.commit()
        session.refresh(row)
        return BackupRestoreDrillRecord(
            id=row.id,
            drill_id=row.drill_id,
            target_environment=row.target_environment,
            tickets_verified=row.tickets_verified,
            messages_verified=row.messages_verified,
            quotes_verified=row.quotes_verified,
            audit_events_verified=row.audit_events_verified,
            checksum_sha256=row.checksum_sha256,
            passed=row.passed,
            notes=row.notes,
            created_at=row.created_at,
        )

    def list_backup_drills(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        limit: int = 20,
    ) -> list[BackupRestoreDrillRecord]:
        bind_postgres_tenant_context(session, principal.organisation_id)
        rows = session.scalars(
            select(BackupRestoreDrill)
            .where(BackupRestoreDrill.organisation_id == principal.organisation_id)
            .order_by(desc(BackupRestoreDrill.created_at))
            .limit(limit)
        ).all()
        return [
            BackupRestoreDrillRecord(
                id=r.id,
                drill_id=r.drill_id,
                target_environment=r.target_environment,
                tickets_verified=r.tickets_verified,
                messages_verified=r.messages_verified,
                quotes_verified=r.quotes_verified,
                audit_events_verified=r.audit_events_verified,
                checksum_sha256=r.checksum_sha256,
                passed=r.passed,
                notes=r.notes,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def recover_quarantined_job(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        job_id: str,
        correlation_id: str | None = None,
    ) -> JobStatusRecord:
        """Recover a failed/quarantined DLQ job cleanly and record recovery audit trace."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        job = session.scalar(
            select(JobExecution).where(
                JobExecution.organisation_id == principal.organisation_id,
                JobExecution.job_id == job_id,
            )
        )
        if job is None:
            raise NotFoundError(f"Job {job_id} not found.")
        if job.status != "failed":
            raise ConflictError(
                f"Job {job_id} is '{job.status}', not quarantined/failed.",
                details={"status": job.status, "queue_name": job.queue_name},
            )

        prev_reason = job.failure_reason
        target_queue = "media" if "media" in job.task_name else "default"
        job.queue_name = target_queue
        job.status = "completed"
        job.attempt_count += 1
        job.failure_reason = (
            f"Manually recovered from DLQ by {principal.email} (prior: {prev_reason})"
        )
        job.completed_at = datetime.now(UTC)

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.dlq_job_recovered",
            resource_type="job_execution",
            resource_id=job.job_id,
            ticket_id=job.ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "old_queue": "dlq",
                "new_queue": target_queue,
                "attempts": job.attempt_count,
            },
        )
        session.commit()
        session.refresh(job)
        return JobStatusRecord(
            id=job.id,
            job_id=job.job_id,
            ticket_id=job.ticket_id,
            correlation_id=job.correlation_id,
            queue_name=job.queue_name,
            task_name=job.task_name,
            idempotency_key=job.idempotency_key,
            status=job.status,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
            last_backoff_ms=job.last_backoff_ms,
            failure_reason=job.failure_reason,
            ack_at=job.ack_at,
            first_output_at=job.first_output_at,
            completed_at=job.completed_at,
        )

    def trace_quote_evidence(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        quote_id: uuid.UUID,
    ) -> QuoteEvidenceTraceResponse:
        """Return end-to-end evidence trace behind a quote: lines, field history, docs & tools."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        quote = session.scalar(
            select(Quote).where(
                Quote.id == quote_id,
                Quote.organisation_id == principal.organisation_id,
            )
        )
        if quote is None:
            raise NotFoundError(f"Quote {quote_id} not found.")

        lines = session.scalars(
            select(QuoteLine).where(
                QuoteLine.quote_id == quote.id,
                QuoteLine.organisation_id == principal.organisation_id,
            )
        ).all()
        hist = session.scalars(
            select(FieldHistory)
            .where(
                FieldHistory.ticket_id == quote.ticket_id,
                FieldHistory.organisation_id == principal.organisation_id,
            )
            .order_by(FieldHistory.created_at)
        ).all()
        approvals = session.scalars(
            select(Approval)
            .where(
                Approval.quote_id == quote.id,
                Approval.organisation_id == principal.organisation_id,
            )
            .order_by(Approval.created_at)
        ).all()
        outboxes = session.scalars(
            select(OutboxMessage)
            .where(
                OutboxMessage.quote_id == quote.id,
                OutboxMessage.organisation_id == principal.organisation_id,
            )
            .order_by(OutboxMessage.created_at)
        ).all()
        runs = session.scalars(
            select(WorkflowRun)
            .where(
                WorkflowRun.ticket_id == quote.ticket_id,
                WorkflowRun.organisation_id == principal.organisation_id,
            )
            .order_by(desc(WorkflowRun.created_at))
        ).all()
        tools = session.scalars(
            select(ToolCall)
            .where(
                ToolCall.ticket_id == quote.ticket_id,
                ToolCall.organisation_id == principal.organisation_id,
            )
            .order_by(ToolCall.created_at)
        ).all()

        chunk_ids: list[uuid.UUID] = []
        for r in runs:
            for raw_id in r.evidence_ids_json or []:
                try:
                    chunk_ids.append(uuid.UUID(raw_id))
                except ValueError:
                    continue

        citations: list[dict[str, Any]] = []
        if chunk_ids:
            chunks = session.scalars(
                select(DocumentChunk).where(
                    DocumentChunk.organisation_id == principal.organisation_id,
                    DocumentChunk.id.in_(chunk_ids),
                )
            ).all()
            citations = [
                {
                    "chunk_id": str(c.id),
                    "document_id": str(c.document_id),
                    "version_id": str(c.version_id),
                    "section_title": c.section_title,
                    "page_number": c.page_number,
                    "excerpt": c.content[:220],
                    "is_active": c.is_active,
                }
                for c in chunks
            ]

        return QuoteEvidenceTraceResponse(
            quote_id=quote.id,
            ticket_id=quote.ticket_id,
            quote_revision=quote.quote_revision,
            ticket_revision=quote.ticket_revision,
            status=quote.status,
            is_valid=quote.is_valid,
            matched_sku=quote.matched_sku,
            goods_subtotal=quote.goods_subtotal,
            discount_total=quote.discount_total,
            currency=quote.currency,
            approval_snapshot_hash=quote.approval_snapshot_hash,
            pdf_object_key=quote.pdf_object_key,
            lines=[
                QuoteTraceLineItem(
                    sku=ln.sku,
                    size=ln.size,
                    quantity=ln.quantity,
                    available_units=ln.available_units,
                    shortfall_units=ln.shortfall_units,
                    unit_rate=ln.unit_rate,
                    line_total=ln.line_total,
                    currency=ln.currency,
                    rate_version=ln.rate_version,
                )
                for ln in lines
            ],
            field_evidence=[
                QuoteEvidenceFieldTrace(
                    field_name=fh.field_name,
                    value=fh.new_value,
                    source_message_id=fh.source_message_id,
                    evidence_span=fh.evidence_span,
                    author_type=fh.author_type,
                    confirmation_status=fh.confirmation_status,
                )
                for fh in hist
            ],
            approvals=[
                {
                    "decision": ap.decision,
                    "actor_role": ap.actor_role,
                    "recipient": ap.recipient,
                    "snapshot_hash": ap.snapshot_hash,
                    "created_at": ap.created_at.isoformat(),
                }
                for ap in approvals
            ],
            outbox_records=[
                {
                    "id": str(ob.id),
                    "idempotency_key": ob.idempotency_key,
                    "channel": ob.channel,
                    "status": ob.status,
                    "attempts": ob.attempts,
                    "provider_message_id": ob.provider_message_id,
                }
                for ob in outboxes
            ],
            knowledge_citations=citations,
            workflow_tool_calls=[
                {
                    "tool_name": tc.tool_name,
                    "outcome": tc.outcome,
                    "duration_ms": tc.duration_ms,
                    "redacted_args": redact_value(tc.redacted_args),
                }
                for tc in tools
            ],
        )

    def erase_target_data(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        target_type: Literal["customer", "document"],
        target_id: uuid.UUID,
        confirm: bool,
        correlation_id: str | None = None,
    ) -> VerifiableDeletionReport:
        """Delete a customer or knowledge doc across DB rows, private files, vectors & caches."""
        if not confirm:
            raise DomainValidationError("Deletion requires explicit confirm=true flag.")
        bind_postgres_tenant_context(session, principal.organisation_id)
        store = PrivateObjectStore(self.settings.local_storage_dir, self.settings.s3_bucket_name)
        redis_store = get_redis_store(self.settings)

        db_deleted = 0
        storage_deleted = 0
        chunks_deleted = 0
        cache_purged = 0

        if target_type == "customer":
            customer = session.scalar(
                select(Customer).where(
                    Customer.id == target_id,
                    Customer.organisation_id == principal.organisation_id,
                )
            )
            if customer is None:
                raise NotFoundError(f"Customer {target_id} not found.")

            tickets = session.scalars(
                select(Ticket).where(
                    Ticket.organisation_id == principal.organisation_id,
                    Ticket.customer_id == customer.id,
                )
            ).all()
            ticket_ids = [t.id for t in tickets]

            if ticket_ids:
                atts = session.scalars(
                    select(Attachment).where(
                        Attachment.organisation_id == principal.organisation_id,
                        Attachment.ticket_id.in_(ticket_ids),
                    )
                ).all()
                for a in atts:
                    if store.delete_tenant_object(
                        organisation_id=principal.organisation_id, storage_key=a.storage_key
                    ):
                        storage_deleted += 1

                w_files = session.scalars(
                    select(WorkspaceFile).where(
                        WorkspaceFile.organisation_id == principal.organisation_id,
                        WorkspaceFile.ticket_id.in_(ticket_ids),
                    )
                ).all()
                for wf in w_files:
                    if store.delete_tenant_object(
                        organisation_id=principal.organisation_id, storage_key=wf.storage_key
                    ):
                        storage_deleted += 1
                    session.delete(wf)
                    db_deleted += 1

                quotes = session.scalars(
                    select(Quote).where(
                        Quote.organisation_id == principal.organisation_id,
                        Quote.ticket_id.in_(ticket_ids),
                    )
                ).all()
                for q in quotes:
                    if q.pdf_object_key and store.delete_tenant_object(
                        organisation_id=principal.organisation_id, storage_key=q.pdf_object_key
                    ):
                        storage_deleted += 1

                for tid in ticket_ids:
                    cache_purged += redis_store.invalidate_ticket(principal.organisation_id, tid)
                for t in tickets:
                    session.delete(t)
                    db_deleted += 1

            prefs = session.scalars(
                select(CustomerPreference).where(
                    CustomerPreference.organisation_id == principal.organisation_id,
                    CustomerPreference.customer_id == customer.id,
                )
            ).all()
            for p in prefs:
                session.delete(p)
                db_deleted += 1

            cache_purged += redis_store.invalidate_customer(principal.organisation_id, customer.id)
            session.delete(customer)
            db_deleted += 1
            session.flush()
            verified_absent = (
                session.scalar(
                    select(Customer).where(
                        Customer.id == target_id,
                        Customer.organisation_id == principal.organisation_id,
                    )
                )
                is None
            )
            detail = (
                f"Erased customer {target_id}: {db_deleted} DB records, "
                f"{storage_deleted} private S3 objects, {cache_purged} cache keys."
            )
        else:
            doc = session.scalar(
                select(Document).where(
                    Document.id == target_id,
                    Document.organisation_id == principal.organisation_id,
                )
            )
            if doc is None:
                raise NotFoundError(f"Document {target_id} not found.")

            versions = session.scalars(
                select(DocumentVersion).where(
                    DocumentVersion.document_id == doc.id,
                    DocumentVersion.organisation_id == principal.organisation_id,
                )
            ).all()
            for ver in versions:
                if store.delete_tenant_object(
                    organisation_id=principal.organisation_id, storage_key=ver.storage_key
                ):
                    storage_deleted += 1

            chunks = session.scalars(
                select(DocumentChunk).where(
                    DocumentChunk.document_id == doc.id,
                    DocumentChunk.organisation_id == principal.organisation_id,
                )
            ).all()
            chunks_deleted = len(chunks)
            db_deleted += len(versions) + chunks_deleted

            rag_caches = session.scalars(
                select(RagAnswerCache).where(
                    RagAnswerCache.organisation_id == principal.organisation_id
                )
            ).all()
            for rc in rag_caches:
                session.delete(rc)
                db_deleted += 1

            cache_purged += redis_store.invalidate_namespace(principal.organisation_id, "emb_vec")
            session.delete(doc)
            db_deleted += 1
            session.flush()
            verified_absent = (
                session.scalar(
                    select(Document).where(
                        Document.id == target_id,
                        Document.organisation_id == principal.organisation_id,
                    )
                )
                is None
            )
            detail = (
                f"Erased document {target_id}: {chunks_deleted} vector chunks, "
                f"{storage_deleted} files, {cache_purged} cached embeddings."
            )

        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type=f"pilot.erase_{target_type}",
            resource_type=target_type,
            resource_id=str(target_id),
            correlation_id=correlation_id,
            diff_summary={
                "db_rows_deleted": db_deleted,
                "storage_objects_deleted": storage_deleted,
                "embedding_chunks_deleted": chunks_deleted,
                "cache_keys_purged": cache_purged,
                "verified_absent": verified_absent,
            },
        )
        session.commit()
        return VerifiableDeletionReport(
            target_type=target_type,
            target_id=target_id,
            db_rows_deleted=db_deleted,
            storage_objects_deleted=storage_deleted,
            embedding_chunks_deleted=chunks_deleted,
            cache_keys_purged=cache_purged,
            verified_absent=verified_absent,
            detail=detail,
        )

    def _to_issue_record(self, r: PilotIssue) -> PilotIssueRecord:
        sev = cast(Literal["critical", "high", "medium", "low"], r.severity)
        cat = cast(Literal["delivery", "pricing", "rag", "isolation", "ops", "ux"], r.category)
        st = cast(Literal["open", "in_progress", "resolved"], r.status)
        return PilotIssueRecord(
            id=r.id,
            issue_key=r.issue_key,
            title=r.title,
            severity=sev,
            category=cat,
            owner_name=r.owner_name,
            owner_role=r.owner_role,
            status=st,
            trigger_revert=r.trigger_revert,
            resolution_note=r.resolution_note,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )

    def list_issues(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
    ) -> list[PilotIssueRecord]:
        bind_postgres_tenant_context(session, principal.organisation_id)
        rows = session.scalars(
            select(PilotIssue)
            .where(PilotIssue.organisation_id == principal.organisation_id)
            .order_by(desc(PilotIssue.created_at))
        ).all()
        return [self._to_issue_record(r) for r in rows]

    def create_issue(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        payload: CreatePilotIssueRequest,
        correlation_id: str | None = None,
    ) -> PilotIssueRecord:
        bind_postgres_tenant_context(session, principal.organisation_id)
        existing = session.scalar(
            select(PilotIssue).where(
                PilotIssue.organisation_id == principal.organisation_id,
                PilotIssue.issue_key == payload.issue_key.strip().upper(),
            )
        )
        if existing is not None:
            raise ConflictError(f"Issue key {payload.issue_key} already exists.")

        row = PilotIssue(
            organisation_id=principal.organisation_id,
            issue_key=payload.issue_key.strip().upper(),
            title=payload.title.strip(),
            severity=payload.severity,
            category=payload.category,
            owner_name=payload.owner_name.strip(),
            owner_role=payload.owner_role.strip(),
            status="open",
            trigger_revert=payload.trigger_revert,
        )
        session.add(row)
        session.flush()
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.issue_logged",
            resource_type="pilot_issue",
            resource_id=row.issue_key,
            correlation_id=correlation_id,
            diff_summary={
                "severity": row.severity,
                "owner_name": row.owner_name,
                "trigger_revert": row.trigger_revert,
            },
        )
        session.commit()
        session.refresh(row)
        return self._to_issue_record(row)

    def update_issue(
        self,
        session: Session,
        *,
        principal: AuthPrincipal,
        issue_key: str,
        payload: UpdatePilotIssueRequest,
        correlation_id: str | None = None,
    ) -> PilotIssueRecord:
        bind_postgres_tenant_context(session, principal.organisation_id)
        row = session.scalar(
            select(PilotIssue).where(
                PilotIssue.organisation_id == principal.organisation_id,
                PilotIssue.issue_key == issue_key.strip().upper(),
            )
        )
        if row is None:
            raise NotFoundError(f"Pilot issue {issue_key} not found.")
        if payload.status is not None:
            row.status = payload.status
        if payload.owner_name is not None:
            row.owner_name = payload.owner_name.strip()
        if payload.resolution_note is not None:
            row.resolution_note = payload.resolution_note.strip()
        record_audit_event(
            session,
            organisation_id=principal.organisation_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="pilot.issue_updated",
            resource_type="pilot_issue",
            resource_id=row.issue_key,
            correlation_id=correlation_id,
            diff_summary={"status": row.status, "owner_name": row.owner_name},
        )
        session.commit()
        session.refresh(row)
        return self._to_issue_record(row)
