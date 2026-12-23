"""Celery background tasks passing only IDs and calling shared apps/api services."""

import uuid

from apps.api.config import get_settings
from apps.api.integrations.outbox import OutboxService
from apps.api.knowledge.storage import PrivateObjectStore
from apps.api.memory.service import MemoryService
from apps.api.scalability.resilience import (
    TransientUpstreamError,
    record_acknowledged_job,
    run_job_with_retry_and_quarantine,
)
from apps.api.workflow.recovery import (
    recover_paused_workflows,
    resume_workflow_from_checkpoint,
)
from celery import Celery
from db.session import create_db_engine, create_session_factory

_settings = get_settings()

celery_app = Celery(
    "enquiryos",
    broker=_settings.celery_broker_url,
    backend=_settings.celery_result_backend,
)
celery_app.conf.update(
    task_always_eager=_settings.celery_task_always_eager,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_default_queue="default",
    task_routes={
        "enquiryos.verify_attachment_object": {"queue": "media"},
        "enquiryos.summarize_ticket_memory": {"queue": "media"},
        "enquiryos.process_media_job": {"queue": "media"},
        "enquiryos.resume_workflow_run": {"queue": "default"},
        "enquiryos.recover_paused_workflows": {"queue": "default"},
        "enquiryos.reconcile_outbox_status": {"queue": "default"},
        "enquiryos.dispatch_with_retry": {"queue": "default"},
    },
)


@celery_app.task(name="enquiryos.verify_attachment_object")  # type: ignore[untyped-decorator]
def verify_attachment_object_task(organisation_id: str, storage_key: str) -> bool:
    """Verify persisted private object readability by ID inside worker context."""
    settings = get_settings()
    store = PrivateObjectStore(settings.local_storage_dir, settings.s3_bucket_name)
    raw = store.read_tenant_object(
        organisation_id=uuid.UUID(organisation_id),
        storage_key=storage_key,
    )
    return raw is not None


@celery_app.task(name="enquiryos.reconcile_outbox_status")  # type: ignore[untyped-decorator]
def list_pending_outbox_ids_task(organisation_id: str) -> list[str]:
    """Read-only ID collector for pending/manual outbox items inside verified tenant."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            items = OutboxService(settings).list_outbox(
                session,
                organisation_id=uuid.UUID(organisation_id),
                status_filter="manual_queue",
            )
            return [str(item.id) for item in items]
    finally:
        engine.dispose()


@celery_app.task(name="enquiryos.resume_workflow_run")  # type: ignore[untyped-decorator]
def resume_workflow_run_task(organisation_id: str, workflow_run_id: str) -> dict[str, object]:
    """Resume a single workflow run idempotently from its durable PostgreSQL checkpoint."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            detail, stats = resume_workflow_from_checkpoint(
                session,
                settings=settings,
                organisation_id=uuid.UUID(organisation_id),
                workflow_run_id=workflow_run_id,
            )
            return {
                "workflow_run_id": detail.id,
                "status": detail.status,
                "pending_approval": detail.pending_approval,
                "ticket_revision": detail.ticket_revision,
                "duplicate_sends_prevented": stats["duplicate_sends_prevented"],
            }
    finally:
        engine.dispose()


@celery_app.task(name="enquiryos.recover_paused_workflows")  # type: ignore[untyped-decorator]
def recover_paused_workflows_task(organisation_id: str) -> dict[str, object]:
    """Worker startup recovery task scanning paused workflows inside tenant scope."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            report = recover_paused_workflows(
                session,
                settings=settings,
                organisation_id=uuid.UUID(organisation_id),
            )
            return report.model_dump()
    finally:
        engine.dispose()


@celery_app.task(name="enquiryos.summarize_ticket_memory")  # type: ignore[untyped-decorator]
def summarize_ticket_memory_task(organisation_id: str, ticket_id: str) -> dict[str, int]:
    """Recompute rolling conversation summary & 4k-token budget metrics by ID."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            snap = MemoryService(settings).get_ticket_memory_snapshot(
                session,
                organisation_id=uuid.UUID(organisation_id),
                ticket_id=uuid.UUID(ticket_id),
            )
            return {
                "total_used_tokens": snap.budget.total_used,
                "full_history_tokens": snap.budget.full_history_tokens,
            }
    finally:
        engine.dispose()


@celery_app.task(name="enquiryos.dispatch_with_retry")  # type: ignore[untyped-decorator]
def dispatch_with_retry_task(
    organisation_id: str,
    job_id: str,
    idempotency_key: str,
    simulate_transient_failures: int = 0,
) -> dict[str, object]:
    """Execute default-queue task with up to 3 jittered backoff retries and quarantine."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    org_uuid = uuid.UUID(organisation_id)
    try:
        with session_factory() as session:
            job_row, _created = record_acknowledged_job(
                session,
                organisation_id=org_uuid,
                job_id=job_id,
                task_name="enquiryos.dispatch_with_retry",
                queue_name="default",
                idempotency_key=idempotency_key,
                max_attempts=settings.worker_max_retries,
            )

            def _attempt_fn(attempt: int) -> str:
                if attempt <= simulate_transient_failures:
                    raise TransientUpstreamError(
                        "RATE_LIMIT_429",
                        f"Simulated upstream 429 on attempt {attempt}",
                    )
                return "dispatched"

            ok, res = run_job_with_retry_and_quarantine(
                session,
                job_row=job_row,
                fn=_attempt_fn,
                base_backoff_ms=settings.worker_retry_base_ms,
            )
            session.commit()
            return {
                "job_id": job_row.job_id,
                "status": job_row.status,
                "queue_name": job_row.queue_name,
                "attempts": job_row.attempt_count,
                "last_backoff_ms": job_row.last_backoff_ms,
                "failure_reason": job_row.failure_reason,
                "succeeded": ok,
                "result": res,
            }
    finally:
        engine.dispose()


@celery_app.task(name="enquiryos.process_media_job")  # type: ignore[untyped-decorator]
def process_media_job_task(
    organisation_id: str,
    job_id: str,
    storage_key: str,
    simulate_s3_outage: bool = False,
) -> dict[str, object]:
    """Execute heavy media/OCR worker-pool task strictly isolated from default API queue."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    org_uuid = uuid.UUID(organisation_id)
    try:
        with session_factory() as session:
            job_row, _created = record_acknowledged_job(
                session,
                organisation_id=org_uuid,
                job_id=job_id,
                task_name="enquiryos.process_media_job",
                queue_name="media",
                idempotency_key=f"media:{job_id}:{storage_key}",
                max_attempts=settings.worker_max_retries,
            )

            def _media_attempt(attempt: int) -> bool:
                if simulate_s3_outage:
                    raise TransientUpstreamError(
                        "S3_UNAVAILABLE_503",
                        f"Object storage timeout on attempt {attempt} for {storage_key}",
                    )
                store = PrivateObjectStore(settings.local_storage_dir, settings.s3_bucket_name)
                return (
                    store.read_tenant_object(organisation_id=org_uuid, storage_key=storage_key)
                    is not None
                )

            ok, _res = run_job_with_retry_and_quarantine(
                session,
                job_row=job_row,
                fn=_media_attempt,
                base_backoff_ms=settings.worker_retry_base_ms,
            )
            session.commit()
            return {
                "job_id": job_row.job_id,
                "status": job_row.status,
                "queue_name": job_row.queue_name,
                "attempts": job_row.attempt_count,
                "failure_reason": job_row.failure_reason,
                "succeeded": ok,
            }
    finally:
        engine.dispose()
