"""Celery background tasks passing only IDs and calling shared apps/api services."""

import uuid

from apps.api.config import get_settings
from apps.api.integrations.outbox import OutboxService
from apps.api.knowledge.storage import PrivateObjectStore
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
