"""Module 09 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 11).

Deliberately index an outdated policy document -> eval report pinpoints affected
question, outdated retrieved version, and unsupported answer while blocking
deployment -> restore active valid index -> rerun -> regression clears.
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
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module09_acceptance_stale_policy_block_pinpoint_and_recovery(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module09_acceptance.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+pysqlite:///{db_file.as_posix()}",
        model_provider="mock",
        rag_backend="deterministic",
        local_storage_dir=tmp_path / "storage",
        products_csv_path=PROJECT_ROOT / "fixtures" / "products.csv",
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        seed_default_workspace(session, settings.products_csv_path, dev_password="dev-password-123")

    app = create_app(settings=settings, db_engine=engine, auto_seed=False)
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert int(health["module"]) >= 9

        hdr = _auth_header(client, "admin@enquiryos.local", "dev-password-123")

        # Step 1: Run healthy baseline first
        clean_run = client.post(
            "/v1/evals",
            headers=hdr,
            json={
                "split": "eval",
                "retrieval_mode": "hybrid_rerank",
                "generation_mode": "grounded",
                "run_ablations": False,
                "inject_stale_policy": False,
            },
        )
        assert clean_run.status_code == 201, clean_run.text
        clean_body = clean_run.json()
        assert clean_body["deployment_blocked"] is False, (
            clean_body["block_reasons"],
            clean_body["failures"][:5],
        )
        assert clean_body["scores"]["unsupported_claim_regressions"] == 0

        # Step 2: Deliberately index an outdated/stale shipping policy document
        stale_run = client.post(
            "/v1/evals",
            headers=hdr,
            json={
                "split": "eval",
                "retrieval_mode": "hybrid_rerank",
                "generation_mode": "grounded",
                "run_ablations": False,
                "inject_stale_policy": True,
            },
        )
        assert stale_run.status_code == 201
        stale_body = stale_run.json()

        # Deployment MUST be blocked and pinpoint question + stale version + claim
        assert stale_body["status"] == "blocked"
        assert stale_body["deployment_blocked"] is True
        assert stale_body["scores"]["unsupported_claim_regressions"] >= 1
        assert stale_body["block_reasons"]

        stale_failures = [f for f in stale_body["failures"] if f["case_id"] == "eval-031"]
        assert len(stale_failures) == 1
        trace = stale_failures[0]
        assert trace["failure_type"] == "stale_policy"
        assert trace["severity"] == "critical"
        assert (
            trace["question"]
            == "Do orders of 250 units qualify for free express air freight worldwide?"
        )
        assert "company_shipping_policy_v0_stale.txt" in (trace["retrieved_document_version"] or "")
        assert trace["unsupported_claim"] is not None
        assert "free express air freight" in trace["unsupported_claim"].lower()

        # Release approval is strictly blocked until resolved
        blocked_signoff = client.post(
            f"/v1/evals/{stale_body['id']}/review",
            headers=hdr,
            json={"case_id": "__release__", "verdict": "approve_release"},
        )
        assert blocked_signoff.status_code == 409

        # Step 3: Restore active valid shipping policy and re-run -> regression clears
        restored_run = client.post(
            "/v1/evals",
            headers=hdr,
            json={
                "split": "eval",
                "retrieval_mode": "hybrid_rerank",
                "generation_mode": "grounded",
                "run_ablations": True,
                "inject_stale_policy": False,
            },
        )
        assert restored_run.status_code == 201
        restored_body = restored_run.json()
        assert restored_body["status"] == "completed"
        assert restored_body["deployment_blocked"] is False
        assert restored_body["scores"]["unsupported_claim_regressions"] == 0
        assert restored_body["scores"]["critical_failures"] == 0

        diff = restored_body["diff_from_previous"]
        assert diff is not None
        assert diff["previous_run_id"] == stale_body["id"]
        assert "eval-031" in diff["resolved_failure_case_ids"]
        assert diff["critical_failures_delta"] < 0
    engine.dispose()
