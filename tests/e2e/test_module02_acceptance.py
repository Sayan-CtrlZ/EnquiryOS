"""Module 02 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 4).

Acceptance requirement:
Deliver one buyer message twice, restart the API process, then deliver a correction
changing total quantity from 500 to 600. Verify one ticket exists, both distinct
messages are stored, the correction (500 -> 600) is visible in field_history, any
prior quote is invalidated, and the changed total requires a fresh size split before
re-quoting.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.session import create_db_engine
from fastapi.testclient import TestClient


@contextmanager
def _create_client_for_db(
    db_url: str, *, init_schema: bool = False
) -> Generator[TestClient, None, None]:
    engine = create_db_engine(db_url)
    if init_schema:
        Base.metadata.create_all(engine)
    app = create_app(
        Settings(model_provider="mock", database_url=db_url),
        db_engine=engine,
        auto_seed=True,
    )
    with TestClient(app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login.status_code == 200
        yield client


def test_module02_acceptance_dedup_restart_and_500_to_600_correction(tmp_path: Path) -> None:
    db_file = tmp_path / "module02_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    initial_payload = {
        "channel": "web_chat",
        "external_id": "dubai-buyer-01",
        "provider_message_id": "provider-msg-001",
        "thread_reference": "thread-dubai-01",
        "buyer_timezone": "Asia/Dubai",
        "reference_time": "2026-12-22T10:00:00+04:00",
        "text": (
            "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
            "plain, delivered to Dubai before 15 January 2027?"
        ),
    }

    # Boot 1: Deliver the same message twice and create an initial quote draft
    with _create_client_for_db(db_url, init_schema=True) as client1:
        first_delivery = client1.post("/v1/messages", json=initial_payload)
        assert first_delivery.status_code == 202
        first_body = first_delivery.json()
        assert first_body["deduplicated"] is False
        ticket_id = first_body["ticket_id"]
        job_id = first_body["job_id"]

        duplicate_delivery = client1.post("/v1/messages", json=initial_payload)
        assert duplicate_delivery.status_code == 202
        dup_body = duplicate_delivery.json()
        assert dup_body["deduplicated"] is True
        assert dup_body["ticket_id"] == ticket_id
        assert dup_body["job_id"] == job_id

        detail_before = client1.get(f"/v1/tickets/{ticket_id}").json()
        quote_res = client1.post(
            "/v1/quotes",
            json={"ticket_id": ticket_id, "ticket_revision": detail_before["revision"]},
        )
        assert quote_res.status_code == 201
        quote_v1 = quote_res.json()
        assert quote_v1["goods_subtotal"] == "2100.00"
        assert quote_v1["is_valid"] is True

    # Boot 2: Simulate full API process restart against the persisted database
    with _create_client_for_db(db_url, init_schema=False) as client2:
        tickets_after_restart = client2.get("/v1/tickets").json()
        assert len(tickets_after_restart) == 1
        assert tickets_after_restart[0]["id"] == ticket_id

        correction_res = client2.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "dubai-buyer-01",
                "provider_message_id": "provider-msg-002",
                "thread_reference": "thread-dubai-01",
                "buyer_timezone": "Asia/Dubai",
                "reference_time": "2026-12-22T11:00:00+04:00",
                "text": "Please update total quantity from 500 to 600 units.",
            },
        )
        assert correction_res.status_code == 202
        corr_body = correction_res.json()
        assert corr_body["deduplicated"] is False
        assert corr_body["ticket_id"] == ticket_id

        all_tickets = client2.get("/v1/tickets").json()
        assert len(all_tickets) == 1

        detail_after = client2.get(f"/v1/tickets/{ticket_id}").json()
        assert len(detail_after["messages"]) == 2
        assert [m["provider_message_id"] for m in detail_after["messages"]] == [
            "provider-msg-001",
            "provider-msg-002",
        ]

        # Verify correction 500 -> 600 recorded in field_history
        qty_changes = [
            fh
            for fh in detail_after["field_history"]
            if fh["field_name"] == "requested_total_units"
        ]
        assert any(
            fh["old_value"] == 500 and fh["new_value"] == 600 for fh in qty_changes
        )

        # Verify prior quote is invalidated
        assert detail_after["active_quote"] is None
        assert len(detail_after["quotes"]) == 1
        assert detail_after["quotes"][0]["is_valid"] is False
        assert detail_after["quotes"][0]["status"] == "invalidated"

        # Changed total requires a fresh size split before re-quoting
        assert detail_after["fields"]["requested_total_units"] == 600
        assert detail_after["fields"]["quantities_by_size"] is None
        assert detail_after["stage"] == "clarifying"

        blocked_quote = client2.post(
            "/v1/quotes",
            json={"ticket_id": ticket_id, "ticket_revision": detail_after["revision"]},
        )
        assert blocked_quote.status_code == 422

        # Approving the invalidated v1 quote must also fail with 409 Conflict
        stale_approve = client2.post(
            f"/v1/quotes/{quote_v1['id']}/approve",
            json={"quote_revision": quote_v1["quote_revision"], "decision": "approve"},
        )
        assert stale_approve.status_code == 409

        # Supplying a fresh size split for 600 units allows v2 quote -> approve -> simulated send
        fresh_split = client2.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "dubai-buyer-01",
                "provider_message_id": "provider-msg-003",
                "thread_reference": "thread-dubai-01",
                "buyer_timezone": "Asia/Dubai",
                "text": "200 M, 300 L, 100 XL",
            },
        )
        assert fresh_split.status_code == 202
        ready_detail = client2.get(f"/v1/tickets/{ticket_id}").json()
        assert ready_detail["stage"] == "ready"

        quote_v2_res = client2.post(
            "/v1/quotes",
            json={"ticket_id": ticket_id, "ticket_revision": ready_detail["revision"]},
        )
        assert quote_v2_res.status_code == 201
        quote_v2 = quote_v2_res.json()
        assert quote_v2["quote_revision"] == 2
        assert quote_v2["goods_subtotal"] == "2520.00"

        approved_res = client2.post(
            f"/v1/quotes/{quote_v2['id']}/approve",
            json={"quote_revision": 2, "decision": "approve"},
        )
        assert approved_res.status_code == 200
        assert approved_res.json()["status"] == "approved"

        sent_res = client2.post(
            f"/v1/quotes/{quote_v2['id']}/send",
            json={"quote_revision": 2, "channel": "simulated_email"},
        )
        assert sent_res.status_code == 200
        assert sent_res.json()["status"] == "sent"
        assert sent_res.json()["delivery_simulation_id"].startswith("sim_")
