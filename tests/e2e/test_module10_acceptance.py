"""Module 10 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 12).

Verifies freezing hyperparameters & validation threshold BEFORE held-out test,
reporting Macro-F1, per-class F1, 10x10 confusion matrix, warmed p95, cost per 1k
including fallbacks, and retaining simpler baseline when fallback overhead wipes out savings.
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


def test_module10_acceptance_frozen_routing_metrics_and_negative_result_fallback(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module10_acceptance.db"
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
        assert int(health["module"]) >= 10
        hdr = _auth_header(client, "admin@enquiryos.local", "dev-password-123")

        # Run 1: Standard validation-frozen experiment across all baselines & models
        std_res = client.post(
            "/v1/intent-routing/experiments",
            headers=hdr,
            json={
                "seed": 42,
                "train_compact_encoder": True,
                "run_quantization_benchmark": True,
                "run_lora_study": False,
                "encoder_epochs": 6,
                "hosted_provider": "mock",
            },
        )
        assert std_res.status_code == 201, std_res.text
        std = std_res.json()

        assert std["routing_policy"]["tuned_on_split"] == "val"
        assert 0.50 <= std["frozen_threshold"] <= 0.85
        for row in std["comparisons"]:
            assert len(row["per_class_f1"]) == 10
            assert len(row["confusion_matrix"]) == 10
            assert all(len(c_row) == 10 for c_row in row["confusion_matrix"])
            assert row["warmed_p95_latency_ms"] >= 0.0
            assert float(row["estimated_cost_per_1k_usd"]) >= 0.0

        # Run 2: Strict ultra-high threshold forces high fallback -> savings disappear ->
        # must honestly mark negative_result=True and retain baseline!
        neg_res = client.post(
            "/v1/intent-routing/experiments",
            headers=hdr,
            json={
                "seed": 42,
                "train_compact_encoder": False,
                "run_quantization_benchmark": False,
                "run_lora_study": False,
                "hosted_provider": "mock",
                "force_negative_threshold": 0.999,
            },
        )
        assert neg_res.status_code == 201, neg_res.text
        neg = neg_res.json()

        assert neg["negative_result"] is True
        assert neg["decision"] == "retain_baseline_negative_result"
        assert neg["routing_policy"]["net_cost_savings_pct_vs_hosted"] < 40.0
        tfidf_row = next(r for r in neg["comparisons"] if r["model_id"] == "tfidf_logreg")
        assert tfidf_row["fallback_rate"] > 0.60
    engine.dispose()
