"""Module 08 E2E Acceptance Test: 50-msg correction, irrelevant doc, worker restart mid-approval."""

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from apps.api.memory.redis_store import reset_redis_stores_for_tests
from apps.api.workflow.recovery import recover_paused_workflows, resume_workflow_from_checkpoint
from db.base import Base
from db.models import OutboxMessage, Quote
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient
from sqlalchemy import select


@contextmanager
def _client_env(tmp_path: Path) -> Generator[tuple[TestClient, Settings], None, None]:
    reset_redis_stores_for_tests()
    db_file = tmp_path / "m8_e2e.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
        auth_secret_key="m8-e2e-secret",
        redis_url="redis://127.0.0.1:1/0",
    )
    app = create_app(settings=settings, db_engine=engine, auto_seed=True)
    try:
        with TestClient(app) as client:
            yield client, settings
    finally:
        engine.dispose()


def _login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/v1/auth/login",
        json={"email": email, "password": "enquiryos-dev-pass"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module08_50_messages_quantity_correction_irrelevant_doc_and_worker_crash_recovery(
    tmp_path: Path,
) -> None:
    """PRD Page 10 Acceptance Test:
    - Simulate 50-message conversation with quantity correction (500 -> 600) + irrelevant document.
    - Crash & restart worker while paused awaiting approval (and replay after send).
    - Verify corrected qty=600, irrelevant doc filtered, 1 pending action, 0 duplicate sends,
      and <= 4,000 packed tokens cleanly below full-history token count.
    """
    with _client_env(tmp_path) as (client, settings):
        hdr = _login(client, "lead@enquiryos.local")

        # 1) Upload one RELEVANT policy doc and one IRRELEVANT document
        rel_doc = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Cotton T-shirt Export Rules",
                "document_type": "policy",
                "chunk_strategy": "section",
            },
            files={
                "file": (
                    "export_rules.txt",
                    (
                        b"# Cotton T-shirt Export Terms\n"
                        b"Dubai delivery for black cotton T-shirts excludes freight."
                    ),
                    "text/plain",
                )
            },
        )
        assert rel_doc.status_code == 201

        irr_doc = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Cafeteria Weekly Lunch Menu",
                "document_type": "other",
                "chunk_strategy": "section",
            },
            files={
                "file": (
                    "lunch_menu.txt",
                    b"# Lunch Specials\nMonday tomato pasta, Tuesday grilled halloumi salad.",
                    "text/plain",
                )
            },
        )
        assert irr_doc.status_code == 201
        irr_doc_id = irr_doc.json()["document_id"]

        # 2) Start initial enquiry (qty 500)
        init_res = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-50turn",
                "provider_message_id": "m8-turn-01",
                "thread_reference": "thr-50-msg",
                "text": (
                    "Turn 1: Quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027."
                ),
            },
        )
        assert init_res.status_code == 202
        ticket_id = init_res.json()["ticket_id"]

        # 3) Add 48 intermediate follow-up chatter turns + explicit quantity correction in turn 50
        for turn in range(2, 50):
            body_text = (
                f"Follow-up turn {turn}: checking embroidery stitch tolerances, carton weight, "
                f"port clearance schedule, and warehouse readiness for Dubai batch {turn}."
            )
            r = client.post(
                "/v1/messages",
                headers=hdr,
                json={
                    "channel": "web_chat",
                    "external_id": "buyer-50turn",
                    "provider_message_id": f"m8-turn-{turn:02d}",
                    "thread_reference": "thr-50-msg",
                    "text": body_text,
                },
            )
            assert r.status_code == 202
            assert r.json()["ticket_id"] == ticket_id

        corr_res = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-50turn",
                "provider_message_id": "m8-turn-50",
                "thread_reference": "thr-50-msg",
                "text": (
                    "Correction: change total quantity from 500 to 600 black cotton T-shirts, "
                    "100 S, 200 M, 300 L, plain, delivered to Dubai before 15 January 2027."
                ),
            },
        )
        assert corr_res.status_code == 202
        wf_run_id = corr_res.json()["workflow_run_id"]
        assert wf_run_id is not None

        # 4) Verify memory snapshot, token reduction, superseded history & irrelevant doc exclusion
        mem = client.get(f"/v1/tickets/{ticket_id}/memory", headers=hdr).json()
        assert mem["summary"]["message_count_covered"] == 50
        assert mem["summary"]["confirmed_facts"]["requested_total_units"] == 600
        assert mem["summary"]["confirmed_facts"]["quantities_by_size"] == {
            "S": 100,
            "M": 200,
            "L": 300,
        }
        assert any(
            sf["field_name"] == "requested_total_units"
            and sf["old_value"] == 500
            and sf["new_value"] == 600
            for sf in mem["summary"]["superseded_facts"]
        )
        assert mem["budget"]["total_used"] <= 4000
        assert mem["budget"]["instructions_used"] <= 700
        assert mem["budget"]["state_used"] <= 800
        assert mem["budget"]["messages_used"] <= 1000
        assert mem["budget"]["evidence_used"] <= 1500
        assert mem["budget"]["total_used"] < mem["budget"]["full_history_tokens"]
        assert mem["budget"]["tokens_saved"] > 0
        assert any("Cafeteria Weekly Lunch Menu" in s for s in mem["filtered_irrelevant_sources"])
        assert "tomato pasta" not in mem["packed_prompt_preview"]["evidence"]

        # Verify workflow evidence_ids omit irrelevant lunch menu document
        wf = client.get(f"/v1/workflows/{wf_run_id}", headers=hdr).json()
        assert all(irr_doc_id not in eid for eid in wf["evidence_ids"])

        # 5) Create draft quote -> pauses workflow awaiting approval with durable PG checkpoint
        ticket_detail = client.get(f"/v1/tickets/{ticket_id}", headers=hdr).json()
        assert ticket_detail["fields"]["requested_total_units"] == 600

        quote_res = client.post(
            "/v1/quotes",
            headers=hdr,
            json={"ticket_id": ticket_id, "ticket_revision": ticket_detail["revision"]},
        )
        assert quote_res.status_code == 201, quote_res.text
        quote = quote_res.json()
        assert quote["goods_subtotal"] == "2520.00"  # 600 * 4.20

        # 6) Simulate Celery worker crash + restart BEFORE approval completes (run recovery twice!)
        reset_redis_stores_for_tests()
        rec1 = client.post("/v1/workflows/recover", headers=hdr)
        assert rec1.status_code == 200
        rec2 = client.post(f"/v1/workflows/{wf_run_id}/resume", headers=hdr)
        assert rec2.status_code == 200
        resumed_wf = rec2.json()
        assert resumed_wf["status"] == "paused_approval"
        assert resumed_wf["pending_approval"] is True
        assert resumed_wf["resumed_from_checkpoint_id"] is not None
        assert any(cp["checkpoint_phase"] == "resumed" for cp in resumed_wf["checkpoints"])

        # Exactly ONE pending quote/action exists, quantity is 600, ZERO outbound sends
        engine = create_db_engine(settings.database_url)
        sf = create_session_factory(engine)
        try:
            with sf() as db_sess:
                tid_uuid = uuid.UUID(str(quote["ticket_id"]))
                qid_uuid = uuid.UUID(str(quote["id"]))
                pending_quotes = db_sess.scalars(
                    select(Quote).where(Quote.ticket_id == tid_uuid)
                ).all()
                active_review = [
                    q for q in pending_quotes if q.is_valid and q.status == "in_review"
                ]
                assert len(active_review) == 1
                outbox_pre = db_sess.scalars(
                    select(OutboxMessage).where(OutboxMessage.quote_id == qid_uuid)
                ).all()
                assert len(outbox_pre) == 0

            # 7) Approve & dispatch once, then restart/recover again -> 0 duplicate sends
            app_res = client.post(
                f"/v1/quotes/{quote['id']}/approve",
                headers=hdr,
                json={"quote_revision": quote["quote_revision"], "decision": "approve"},
            )
            assert app_res.status_code == 200

            send_res = client.post(
                f"/v1/quotes/{quote['id']}/send",
                headers=hdr,
                json={
                    "quote_revision": quote["quote_revision"],
                    "channel": "simulated_email",
                    "idempotency_key": f"m8-send-{quote['id']}",
                },
            )
            assert send_res.status_code == 200

            # Restart worker again -> explicit resume & scan must prevent duplicate send
            reset_redis_stores_for_tests()
            with sf() as db_sess:
                from db.seed import DEFAULT_ORGANISATION_ID

                post_rec = recover_paused_workflows(
                    db_sess,
                    settings=settings,
                    organisation_id=DEFAULT_ORGANISATION_ID,
                )
                assert post_rec.resumed_count == 0
                _, replay_stats = resume_workflow_from_checkpoint(
                    db_sess,
                    settings=settings,
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    workflow_run_id=wf_run_id,
                )
                assert replay_stats["duplicate_sends_prevented"] >= 1
                outbox_post = db_sess.scalars(
                    select(OutboxMessage).where(
                        OutboxMessage.quote_id == uuid.UUID(str(quote["id"]))
                    )
                ).all()
                assert len(outbox_post) == 1
        finally:
            engine.dispose()
