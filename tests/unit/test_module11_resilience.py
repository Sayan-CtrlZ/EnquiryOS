"""Unit tests for Module 11 caching, org quotas/backpressure, backoff & queue routing."""

from __future__ import annotations

import uuid
from pathlib import Path

from apps.api.knowledge.embedder import CachedEmbeddingProvider, DeterministicBGEAdapter
from apps.api.memory.redis_store import RedisMemoryStore
from apps.api.scalability.resilience import (
    TransientUpstreamError,
    check_org_quota,
    compute_backoff_with_jitter_ms,
    record_acknowledged_job,
    run_job_with_retry_and_quarantine,
)
from db.base import Base
from db.models import Organisation
from db.session import create_db_engine, create_session_factory
from workers.tasks import celery_app


def test_embedding_cache_is_tenant_and_model_scoped() -> None:
    store = RedisMemoryStore("")  # In-memory fallback
    inner = DeterministicBGEAdapter(model_name="bge-m3-test", dimension=64)
    cached = CachedEmbeddingProvider(inner, store)

    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    texts = ["A5 Double Wall Box GSM 300", " Kraft Liner Reel 180gsm"]

    # First call for Org A misses cache and calls inner embedder once
    v_a1 = cached.embed_for_org(org_a, texts)
    assert len(v_a1) == 2
    assert inner.embed_calls == 1
    assert cached.cache_misses == 2
    assert cached.cache_hits == 0

    # Repeat call for Org A serves from cache with ZERO additional inner embed calls
    v_a2 = cached.embed_for_org(org_a, texts)
    assert v_a2 == v_a1
    assert inner.embed_calls == 1
    assert cached.cache_hits == 2

    # Different tenant Org B does NOT share Org A cache entries
    _ = cached.embed_for_org(org_b, texts)
    assert inner.embed_calls == 2
    assert cached.cache_misses == 4

    # Different model version bypasses stale vector cache even for Org A
    inner_v2 = DeterministicBGEAdapter(model_name="bge-m3-v2", dimension=64)
    cached_v2 = CachedEmbeddingProvider(inner_v2, store)
    _ = cached_v2.embed_for_org(org_a, texts)
    assert inner_v2.embed_calls == 1
    assert cached_v2.cache_misses == 2


def test_org_quota_rate_limit_and_worker_backpressure_isolation(tmp_path: Path) -> None:
    db_file = tmp_path / "quota_unit.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    store = RedisMemoryStore("")

    org_a = uuid.uuid4()
    org_b = uuid.uuid4()

    with sf() as session:
        session.add(Organisation(id=org_a, slug="quota-org-a", name="Quota Org A"))
        session.add(Organisation(id=org_b, slug="quota-org-b", name="Quota Org B"))
        session.commit()

        # 1) RPM quota blocks Org A at request 4 while Org B stays allowed
        for _ in range(3):
            res = check_org_quota(
                session,
                store,
                organisation_id=org_a,
                rpm_limit=3,
                max_pending_jobs=50,
            )
            assert res.allowed is True

        blocked_a = check_org_quota(
            session,
            store,
            organisation_id=org_a,
            rpm_limit=3,
            max_pending_jobs=50,
        )
        assert blocked_a.allowed is False
        assert blocked_a.retry_after_seconds >= 1
        assert "rate limit" in (blocked_a.reason or "").lower()

        allowed_b = check_org_quota(
            session,
            store,
            organisation_id=org_b,
            rpm_limit=3,
            max_pending_jobs=50,
        )
        assert allowed_b.allowed is True

        # 2) Pending queue depth backpressure blocks Org B when >= max_pending_jobs
        for idx in range(2):
            record_acknowledged_job(
                session,
                organisation_id=org_b,
                job_id=f"job_bp_{idx}",
                task_name="enquiryos.process_media_job",
                queue_name="media",
                idempotency_key=f"bp-key-{idx}",
            )
        session.commit()

        backpressure_b = check_org_quota(
            session,
            store,
            organisation_id=org_b,
            rpm_limit=100,
            max_pending_jobs=2,
        )
        assert backpressure_b.allowed is False
        assert backpressure_b.pending_jobs == 2
        assert "backpressure" in (backpressure_b.reason or "").lower()


def test_backoff_jitter_and_quarantine_behavior(tmp_path: Path) -> None:
    d1 = compute_backoff_with_jitter_ms(1, base_ms=20, max_ms=500, jitter_seed="seed-x")
    d2 = compute_backoff_with_jitter_ms(2, base_ms=20, max_ms=500, jitter_seed="seed-x")
    d3 = compute_backoff_with_jitter_ms(3, base_ms=20, max_ms=500, jitter_seed="seed-x")
    assert 20 <= d1 <= 40
    assert 40 <= d2 <= 80
    assert 80 <= d3 <= 160
    assert d1 == compute_backoff_with_jitter_ms(1, base_ms=20, max_ms=500, jitter_seed="seed-x")

    db_file = tmp_path / "quarantine_unit.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    org_id = uuid.uuid4()
    with sf() as session:
        session.add(Organisation(id=org_id, slug="q-org", name="Q Org"))
        session.commit()

        job, _ = record_acknowledged_job(
            session,
            organisation_id=org_id,
            job_id="job_quarantine_1",
            task_name="enquiryos.process_media_job",
            queue_name="media",
            idempotency_key="q-unit-1",
            max_attempts=3,
        )

        def _always_fails(attempt: int) -> str:
            raise TransientUpstreamError("S3_TIMEOUT", f"timeout on {attempt}")

        ok, val = run_job_with_retry_and_quarantine(
            session, job_row=job, fn=_always_fails, base_backoff_ms=5
        )
        session.commit()
        assert ok is False
        assert val is None
        assert job.status == "failed"
        assert job.queue_name == "dlq"
        assert job.attempt_count == 3
        assert job.last_backoff_ms > 0
        assert "S3_TIMEOUT" in (job.failure_reason or "")


def test_celery_queue_isolation_routes() -> None:
    routes = celery_app.conf.task_routes
    assert routes["enquiryos.verify_attachment_object"]["queue"] == "media"
    assert routes["enquiryos.summarize_ticket_memory"]["queue"] == "media"
    assert routes["enquiryos.process_media_job"]["queue"] == "media"
    assert routes["enquiryos.resume_workflow_run"]["queue"] == "default"
    assert routes["enquiryos.recover_paused_workflows"]["queue"] == "default"
    assert routes["enquiryos.reconcile_outbox_status"]["queue"] == "default"
    assert routes["enquiryos.dispatch_with_retry"]["queue"] == "default"
