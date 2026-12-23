"""Module 11 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 13).

Verifies staged 1/10/50 2-org load tiers (ack, first-output, completion),
before/after optimization checks (without caching volatile approval stock),
all 5 crash/retry/quarantine/reconcile/quota recovery drills with 0 duplicate sends,
job status location across completed/failed jobs, and incremental index scaling.
"""

from __future__ import annotations

from pathlib import Path

from apps.api.config import PROJECT_ROOT, Settings
from apps.api.main import create_app
from db.base import Base
from db.seed import seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def _auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module11_acceptance_staged_load_optimization_and_failure_recovery(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module11_acceptance.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+pysqlite:///{db_file.as_posix()}",
        model_provider="mock",
        rag_backend="deterministic",
        local_storage_dir=tmp_path / "storage",
        products_csv_path=PROJECT_ROOT / "fixtures" / "products.csv",
        worker_retry_base_ms=5,
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    with sf() as session:
        seed_default_workspace(session, settings.products_csv_path, dev_password="dev-password-123")

    app = create_app(settings=settings, db_engine=engine, auto_seed=False)
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert int(health["module"]) >= 11

        hdr = _auth_header(client, "admin@enquiryos.local", "dev-password-123")

        res = client.post(
            "/v1/scalability/runs",
            headers=hdr,
            json={
                "concurrencies": [1, 10, 50],
                "events_per_tier": 20,
                "run_optimization_ab": True,
                "run_failure_drills": True,
                "run_index_scale_probe": True,
                "index_seed_sections": 250,
            },
        )
        assert res.status_code == 201, res.text
        data = res.json()

        assert data["provider_mode"] == "mock"
        assert data["duplicate_sends"] == 0
        assert len(data["staged_load"]) == 3
        assert [t["concurrency"] for t in data["staged_load"]] == [1, 10, 50]

        for tier in data["staged_load"]:
            assert tier["events_total"] == 20
            assert len(tier["events_per_org"]) == 2
            mix = tier["workload_mix_counts"]
            assert mix.get("text_60", 0) == 12
            assert mix.get("rag_20", 0) == 4
            assert mix.get("media_10", 0) == 2
            assert mix.get("quote_review_10", 0) == 2
            assert tier["ack_latency_ms"]["p95"] >= 0.0
            assert tier["first_output_latency_ms"]["p95"] >= tier["ack_latency_ms"]["p50"]
            assert tier["completion_latency_ms"]["p99"] >= tier["completion_latency_ms"]["p50"]
            assert tier["throughput_rps"] > 0.0
            assert float(tier["estimated_cost_per_1k_usd"]) >= 0.0

        # Optimization A/B check
        ab = {row["variant"]: row for row in data["optimization_ab"]}
        assert "unoptimized_sequential" in ab
        assert "optimized_parallel_cached" in ab
        seq = ab["unoptimized_sequential"]
        opt = ab["optimized_parallel_cached"]
        assert seq["stock_cache_bypassed_for_approval"] is True
        assert opt["stock_cache_bypassed_for_approval"] is True
        assert opt["embedding_cache_hits"] > 0
        assert opt["embedding_calls_executed"] < seq["embedding_calls_executed"]

        # Failure & recovery drills check
        drills = {d["scenario"]: d for d in data["failure_drills"]}
        expected_scenarios = {
            "crash_after_quote_replay",
            "transient_429_recovery",
            "persistent_s3_quarantine",
            "outbox_timeout_reconcile",
            "org_quota_backpressure",
        }
        assert set(drills.keys()) == expected_scenarios
        for name, drill in drills.items():
            assert drill["passed"] is True, f"Drill failed: {name} -> {drill}"
            assert drill["duplicate_tickets_created"] == 0
            assert drill["duplicate_outbox_sends"] == 0

        # PRD p.13 invariant: every acked job locatable as completed/pending/failed+reason
        jobs = client.get("/v1/scalability/jobs?limit=100", headers=hdr).json()
        assert len(jobs) >= 2
        statuses = {j["status"] for j in jobs}
        assert "completed" in statuses
        assert "failed" in statuses
        failed_with_reason = [j for j in jobs if j["status"] == "failed"]
        assert all(bool(j["failure_reason"]) for j in failed_with_reason)
        assert all(j["queue_name"] == "dlq" for j in failed_with_reason)
        for j in jobs[:2]:
            single = client.get(f"/v1/scalability/jobs/{j['job_id']}", headers=hdr)
            assert single.status_code == 200
            assert single.json()["status"] == j["status"]

        # Incremental knowledge index benchmark
        idx_scale = data["index_scale"]
        assert idx_scale is not None
        assert idx_scale["seeded_sections"] == 250
        assert idx_scale["modified_sections"] == 1
        assert idx_scale["changed_chunk_rows"] >= 1
        assert idx_scale["reused_chunk_rows"] > 0
        assert idx_scale["embedding_calls_executed"] < idx_scale["reused_chunk_rows"]
        assert idx_scale["query_p95_ms"] >= 0.0
