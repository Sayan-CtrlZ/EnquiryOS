"""Integration tests for Module 11 API routes, metrics, quotas, workers & tenant isolation."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from apps.api.auth.passwords import hash_password
from apps.api.config import PROJECT_ROOT, Settings, get_settings
from apps.api.main import create_app
from db.base import Base
from db.models import Membership, Organisation, User
from db.seed import DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient
from workers.tasks import dispatch_with_retry_task, process_media_job_task


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module11_routes_rbac_isolation_quotas_metrics_and_workers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "module11_integration.db"
    db_url = f"sqlite+pysqlite:///{db_file.as_posix()}"
    storage_dir = tmp_path / "storage"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("WORKER_RETRY_BASE_MS", "5")
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    get_settings.cache_clear()

    try:
        settings = Settings(
            app_env="test",
            database_url=db_url,
            model_provider="mock",
            rag_backend="deterministic",
            local_storage_dir=storage_dir,
            products_csv_path=PROJECT_ROOT / "fixtures" / "products.csv",
            worker_retry_base_ms=5,
        )
        engine = create_db_engine(settings.database_url)
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        with sf() as session:
            seed_default_workspace(
                session, settings.products_csv_path, dev_password="dev-password-123"
            )
            other_org_id = uuid.uuid4()
            other_user_id = uuid.uuid4()
            session.add(Organisation(id=other_org_id, slug="other-org-11", name="Other 11"))
            session.add(
                User(
                    id=other_user_id,
                    organisation_id=other_org_id,
                    email="admin@other11.local",
                    full_name="Other 11 Admin",
                    role="admin",
                    password_hash=hash_password("dev-password-123"),
                    session_version=1,
                    is_active=True,
                )
            )
            session.flush()
            session.add(
                Membership(
                    user_id=other_user_id,
                    organisation_id=other_org_id,
                    role="admin",
                    can_approve_quotes=True,
                    is_active=True,
                )
            )
            session.commit()

        app = create_app(settings=settings, db_engine=engine, auto_seed=False)
        with TestClient(app) as client:
            # Unauthenticated checks
            assert client.get("/v1/scalability/runs").status_code == 401
            assert client.get("/v1/scalability/jobs").status_code == 401
            assert client.get("/metrics").status_code == 401
            assert client.post("/v1/scalability/quota-probe", json={}).status_code == 401

            hdr_admin = _login(client, "admin@enquiryos.local", "dev-password-123")
            hdr_rep = _login(client, "rep@enquiryos.local", "dev-password-123")
            hdr_other = _login(client, "admin@other11.local", "dev-password-123")

            # Sales rep cannot launch load/recovery suite (403)
            rep_post = client.post(
                "/v1/scalability/runs",
                headers=hdr_rep,
                json={"concurrencies": [1], "events_per_tier": 10},
            )
            assert rep_post.status_code == 403

            # Admin triggers compact suite
            run_res = client.post(
                "/v1/scalability/runs",
                headers=hdr_admin,
                json={
                    "concurrencies": [1, 10],
                    "events_per_tier": 10,
                    "run_optimization_ab": True,
                    "run_failure_drills": True,
                    "run_index_scale_probe": True,
                    "index_seed_sections": 60,
                },
            )
            assert run_res.status_code == 201, run_res.text
            run_id = run_res.json()["id"]

            # Cross-tenant isolation on runs
            assert (
                client.get(f"/v1/scalability/runs/{run_id}", headers=hdr_other).status_code == 404
            )
            assert client.get("/v1/scalability/runs", headers=hdr_other).json() == []
            assert (
                client.get(f"/v1/scalability/runs/{run_id}", headers=hdr_admin).status_code == 200
            )

            # Eager Celery retry + quarantine tasks bound to same test DB
            retry_ok = dispatch_with_retry_task.apply(
                args=[str(DEFAULT_ORGANISATION_ID), "job_retry_ok_01", "idem-retry-01", 1]
            ).get()
            assert retry_ok["succeeded"] is True
            assert retry_ok["status"] == "completed"
            assert retry_ok["queue_name"] == "default"
            assert retry_ok["attempts"] == 2
            assert int(retry_ok["last_backoff_ms"]) > 0

            media_dlq = process_media_job_task.apply(
                args=[str(DEFAULT_ORGANISATION_ID), "job_media_dlq_01", "missing/file.pdf", True]
            ).get()
            assert media_dlq["succeeded"] is False
            assert media_dlq["status"] == "failed"
            assert media_dlq["queue_name"] == "dlq"
            assert media_dlq["attempts"] == 3
            assert "S3_UNAVAILABLE_503" in str(media_dlq["failure_reason"])

            # Jobs locator API finds both jobs + enforces tenant isolation
            job_ok_res = client.get("/v1/scalability/jobs/job_retry_ok_01", headers=hdr_rep)
            assert job_ok_res.status_code == 200
            assert job_ok_res.json()["status"] == "completed"

            job_dlq_res = client.get("/v1/scalability/jobs/job_media_dlq_01", headers=hdr_rep)
            assert job_dlq_res.status_code == 200
            assert job_dlq_res.json()["status"] == "failed"
            assert job_dlq_res.json()["queue_name"] == "dlq"
            assert "S3_UNAVAILABLE_503" in (job_dlq_res.json()["failure_reason"] or "")

            assert (
                client.get("/v1/scalability/jobs/job_media_dlq_01", headers=hdr_other).status_code
                == 404
            )
            failed_jobs = client.get("/v1/scalability/jobs?status=failed", headers=hdr_admin).json()
            assert any(j["job_id"] == "job_media_dlq_01" for j in failed_jobs)

            # Per-org quota probe triggers 429 for Other Org only
            q1 = client.post(
                "/v1/scalability/quota-probe",
                headers=hdr_other,
                json={"rpm_limit": 2},
            )
            assert q1.status_code == 200
            q2 = client.post(
                "/v1/scalability/quota-probe",
                headers=hdr_other,
                json={"rpm_limit": 2},
            )
            assert q2.status_code == 200
            q3 = client.post(
                "/v1/scalability/quota-probe",
                headers=hdr_other,
                json={"rpm_limit": 2},
            )
            assert q3.status_code == 429
            assert int(q3.headers["Retry-After"]) >= 1
            assert q3.json()["error"]["code"] == "RATE_LIMIT_OR_BACKPRESSURE"

            # Main org quota unaffected by Other Org exhaustion
            q_main = client.post(
                "/v1/scalability/quota-probe",
                headers=hdr_admin,
                json={"rpm_limit": 50},
            )
            assert q_main.status_code == 200

            # Prometheus metrics endpoint renders all expected families
            metrics_res = client.get("/metrics", headers=hdr_admin)
            assert metrics_res.status_code == 200
            assert "text/plain" in metrics_res.headers["content-type"]
            body = metrics_res.text
            assert "enquiryos_http_requests_total" in body
            assert "enquiryos_http_request_duration_ms_bucket" in body
            assert "enquiryos_org_quota_rejections_total" in body
            assert "enquiryos_job_executions_by_status" in body
            assert "enquiryos_db_pool_connections" in body
    finally:
        get_settings.cache_clear()
