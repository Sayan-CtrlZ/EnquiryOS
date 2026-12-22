"""Celery background tasks passing only IDs and calling shared apps/api services."""

import uuid

from celery import Celery
from db.session import create_db_engine, create_session_factory

from apps.api.config import get_settings
from apps.api.integrations.outbox import OutboxService
from apps.api.knowledge.storage import PrivateObjectStore
from apps.api.memory.service import MemoryService
from apps.api.workflow.recovery import (
    recover_paused_workflows,
    resume_workflow_from_checkpoint,
)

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
