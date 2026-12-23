"""Integration tests for Module 08 preferences purge, order isolation, retention & benchmark."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.config import Settings
from apps.api.main import create_app
from apps.api.memory.redis_store import reset_redis_stores_for_tests
from db.base import Base
from db.models import Membership, Organisation, User
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


@contextmanager
def _client_env(tmp_path: Path) -> Generator[TestClient, None, None]:
    reset_redis_stores_for_tests()
    db_file = tmp_path / "m8_int.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    with sf() as db_sess:
        org_b = Organisation(slug="other-co", name="Other Co.", default_timezone="UTC")
        db_sess.add(org_b)
        db_sess.flush()
        user_b = User(
            organisation_id=org_b.id,
            email="ops@otherco.local",
            full_name="Other Ops",
            role="approver",
            password_hash=hash_password("enquiryos-dev-pass"),
            is_active=True,
        )
        db_sess.add(user_b)
        db_sess.flush()
        db_sess.add(
            Membership(
                user_id=user_b.id,
                organisation_id=org_b.id,
                role="approver",
                can_approve_quotes=True,
                is_active=True,
            )
        )
        db_sess.commit()
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
        auth_secret_key="m8-test-secret",
        redis_url="redis://127.0.0.1:1/0",
    )
    app = create_app(settings=settings, db_engine=engine, auto_seed=True)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        engine.dispose()


def _login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/v1/auth/login",
        json={"email": email, "password": "enquiryos-dev-pass"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_customer_preferences_crud_delete_purges_cache_and_isolated_orders(
    tmp_path: Path,
) -> None:
    with _client_env(tmp_path) as client:
        hdr = _login(client, "lead@enquiryos.local")
        org_b_hdr = _login(client, "ops@otherco.local")

        # 1) Create first enquiry order (500 Cotton T-shirts)
        m1 = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-pref-01",
                "provider_message_id": "pref-m1",
                "thread_reference": "order-1",
                "text": (
                    "Quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027."
                ),
            },
        )
        assert m1.status_code == 202
        t1_id = m1.json()["ticket_id"]
        t1_detail = client.get(f"/v1/tickets/{t1_id}", headers=hdr).json()
        cust_id = t1_detail["customer_id"]
        assert cust_id is not None

        # 2) Save & update verified customer preference
        pref_res = client.post(
            f"/v1/customers/{cust_id}/preferences",
            headers=hdr,
            json={
                "pref_key": "packaging",
                "pref_value": "Individual polybags",
                "confirmation_status": "confirmed",
            },
        )
        assert pref_res.status_code == 201
        pref_id = pref_res.json()["id"]

        # Cross-tenant Org B cannot read or delete Org A customer preferences
        assert (
            client.get(f"/v1/customers/{cust_id}/preferences", headers=org_b_hdr).status_code == 404
        )
        assert client.get(f"/v1/tickets/{t1_id}/memory", headers=org_b_hdr).status_code == 404

        mem1 = client.get(f"/v1/tickets/{t1_id}/memory", headers=hdr).json()
        assert len(mem1["preferences"]) == 1
        assert mem1["preferences"][0]["pref_value"] == "Individual polybags"
        assert "Individual polybags" in mem1["packed_prompt_preview"]["state"]

        # Edit preference
        upd_pref = client.patch(
            f"/v1/customers/{cust_id}/preferences/{pref_id}",
            headers=hdr,
            json={"pref_value": "Biodegradable polybags", "confirmation_status": "confirmed"},
        )
        assert upd_pref.status_code == 200
        assert upd_pref.json()["revision"] == 2

        # Delete preference -> never resurfaces in memory or state preview
        del_pref = client.delete(
            f"/v1/customers/{cust_id}/preferences/{pref_id}",
            headers=hdr,
        )
        assert del_pref.status_code == 204
        mem_after_del = client.get(f"/v1/tickets/{t1_id}/memory", headers=hdr).json()
        assert mem_after_del["preferences"] == []
        assert "Biodegradable polybags" not in mem_after_del["packed_prompt_preview"]["state"]

        # 3) Close Order 1 and start Order 2 -> isolated facts (no quantity/date bleed)
        close_res = client.patch(
            f"/v1/tickets/{t1_id}",
            headers=hdr,
            json={
                "expected_revision": t1_detail["revision"],
                "stage": "closed",
                "closed_outcome": "won",
                "closed_reason": "Completed first order",
            },
        )
        assert close_res.status_code == 200

        m2 = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-pref-01",
                "provider_message_id": "pref-m2",
                "thread_reference": "order-2",
                "text": "New order: 300 navy polo shirts, 240 GSM, delivered to Riyadh.",
            },
        )
        assert m2.status_code == 202
        t2_id = m2.json()["ticket_id"]
        assert t2_id != t1_id
        mem2 = client.get(f"/v1/tickets/{t2_id}/memory", headers=hdr).json()
        assert mem2["isolated_from_other_orders"] is True
        assert mem2["summary"]["confirmed_facts"]["requested_total_units"] == 300
        assert mem2["summary"]["confirmed_facts"]["deadline_date"] is None
        assert mem2["summary"]["confirmed_facts"]["quantities_by_size"] is None


def test_retention_enforcement_and_verifier_benchmark_endpoint(tmp_path: Path) -> None:
    with _client_env(tmp_path) as client:
        hdr = _login(client, "lead@enquiryos.local")
        m_res = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-ret-1",
                "provider_message_id": "ret-m1",
                "thread_reference": "thr-ret-1",
                "text": "Quote 500 black cotton T-shirts 220 GSM delivered to Dubai",
            },
        )
        assert m_res.status_code == 202
        tid = m_res.json()["ticket_id"]

        ret = client.post(
            f"/v1/tickets/{tid}/memory/retention-apply",
            headers=hdr,
            json={"retention_days_override": 0},
        )
        assert ret.status_code == 200
        ret_body = ret.json()
        assert ret_body["redacted_messages"] == 1

        # Redacted message no longer appears in active summary or message excerpt cache
        mem = client.get(f"/v1/tickets/{tid}/memory", headers=hdr).json()
        assert mem["summary"]["message_count_covered"] == 0
        assert mem["relevant_excerpts"] == []

        # Reproducible Single-Workflow vs. Separate-Verifier benchmark
        bench = client.get("/v1/workflows/verifier-benchmark", headers=hdr)
        assert bench.status_code == 200
        report = bench.json()
        assert report["cases_count"] == 12
        assert report["single_workflow"]["cases_evaluated"] == 12
        assert (
            report["coordinator_plus_verifier"]["total_input_tokens"]
            > (report["single_workflow"]["total_input_tokens"])
        )
        assert report["recommendation"] == "retain_single_workflow"
