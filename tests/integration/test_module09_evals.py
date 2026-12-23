"""Integration tests for Module 09 API endpoints, ablations, isolation & release review."""

from __future__ import annotations

import uuid
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.config import PROJECT_ROOT, Settings
from apps.api.main import create_app
from db.base import Base
from db.models import Membership, Organisation, User
from db.seed import seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post(
        "/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_module09_evals_api_ablations_isolation_and_human_release_gate(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module09_integration.db"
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
        other_org_id = uuid.uuid4()
        other_user_id = uuid.uuid4()
        session.add(Organisation(id=other_org_id, slug="other-org", name="Other Org"))
        session.add(
            User(
                id=other_user_id,
                organisation_id=other_org_id,
                email="admin@other-org.local",
                full_name="Other Org Admin",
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
        # Unauthenticated requests fail
        assert client.get("/v1/evals/dataset-info").status_code == 401
        assert client.get("/v1/evals").status_code == 401

        hdr_approver = _login(client, "lead@enquiryos.local", "dev-password-123")
        hdr_rep = _login(client, "rep@enquiryos.local", "dev-password-123")
        hdr_other_org = _login(client, "admin@other-org.local", "dev-password-123")

        # 1) Dataset manifest
        manifest = client.get("/v1/evals/dataset-info", headers=hdr_approver)
        assert manifest.status_code == 200
        m_body = manifest.json()
        assert m_body["eval_case_count"] == 100
        assert m_body["dev_case_count"] == 24
        assert m_body["disjoint_verified"] is True

        # 2) Run full grounded eval with single-variable retrieval & generation ablations
        run_res = client.post(
            "/v1/evals",
            headers=hdr_approver,
            json={
                "split": "eval",
                "retrieval_mode": "hybrid_rerank",
                "generation_mode": "grounded",
                "run_ablations": True,
                "inject_stale_policy": False,
            },
        )
        assert run_res.status_code == 201, run_res.text
        detail = run_res.json()
        run_id = detail["id"]

        assert detail["total_cases"] == 100
        assert detail["deployment_blocked"] is False, (
            detail["block_reasons"],
            detail["failures"][:5],
        )
        assert detail["requires_human_review"] is True
        assert detail["human_release_approved"] is None  # Model alone cannot approve release
        assert detail["scores"]["workflow"]["tenant_isolation_passed"] is True
        assert detail["scores"]["workflow"]["duplicate_handling_passed"] is True
        assert detail["scores"]["workflow"]["approval_gate_passed"] is True
        assert detail["scores"]["pricing_regressions"] == 0

        # Check all 4 retrieval modes & both generation modes measured
        ret_modes = [row["mode"] for row in detail["retrieval_ablation"]]
        assert ret_modes == ["vector", "bm25", "hybrid", "hybrid_rerank"]
        hybrid_rerank = next(
            r for r in detail["retrieval_ablation"] if r["mode"] == "hybrid_rerank"
        )
        assert hybrid_rerank["recall_at_5"] >= 0.85

        gen_modes = {row["mode"]: row for row in detail["generation_ablation"]}
        assert set(gen_modes.keys()) == {"direct", "grounded"}
        assert gen_modes["direct"]["unsupported_claims"] > 0
        assert gen_modes["grounded"]["unsupported_claims"] == 0

        # Ops telemetry real measurements
        assert detail["ops_metrics"]["p50_latency_ms"] > 0
        assert detail["ops_metrics"]["p95_latency_ms"] >= detail["ops_metrics"]["p50_latency_ms"]
        assert detail["ops_metrics"]["hardware"]

        # 3) Tenant isolation & RBAC checks
        assert client.get(f"/v1/evals/{run_id}", headers=hdr_other_org).status_code == 404
        assert (
            client.post(
                f"/v1/evals/{run_id}/review",
                headers=hdr_other_org,
                json={"case_id": "__release__", "verdict": "approve_release"},
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/v1/evals/{run_id}/review",
                headers=hdr_rep,
                json={"case_id": "__release__", "verdict": "approve_release"},
            ).status_code
            == 403
        )

        # 4) Approver can sign off clean run
        rev_res = client.post(
            f"/v1/evals/{run_id}/review",
            headers=hdr_approver,
            json={
                "case_id": "__release__",
                "verdict": "approve_release",
                "notes": "Verified clean 100-case baseline and ablations.",
            },
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["human_release_approved"] is True

        # 5) Direct ungrounded generation mode blocks deployment & refuses approve_release
        direct_res = client.post(
            "/v1/evals",
            headers=hdr_approver,
            json={
                "split": "dev",
                "retrieval_mode": "hybrid_rerank",
                "generation_mode": "direct",
                "run_ablations": False,
            },
        )
        assert direct_res.status_code == 201
        direct_body = direct_res.json()
        assert direct_body["deployment_blocked"] is True
        assert direct_body["scores"]["unsupported_claim_regressions"] > 0

        blocked_approve = client.post(
            f"/v1/evals/{direct_body['id']}/review",
            headers=hdr_approver,
            json={"case_id": "__release__", "verdict": "approve_release"},
        )
        assert blocked_approve.status_code == 409
    engine.dispose()
