"""Module 05 End-to-End Acceptance Tests (EnquiryOS_PRD.pdf Page 7).

Acceptance requirements:
1. Approve the USD 2,100.00 quote draft. Change the unit rate from USD 4.20 to
   USD 4.40 before sending. Verify the prior approval fails validation, the quote
   updates to USD 2,200.00 goods subtotal, and fresh approval is required.
2. Clicking Approve or Send twice must never create a second outbound delivery action.
   Record every attempted transition with actor and reason.
"""

from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import Approval, AuditEvent
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient
from sqlalchemy import select


def test_module05_acceptance_stale_approval_reprice_and_double_click_idempotency(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module05_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)

    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        approver_login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert approver_login.status_code == 200
        hdr_app = {"Authorization": f"Bearer {approver_login.json()['access_token']}"}

        admin_login = client.post(
            "/v1/auth/login",
            json={"email": "admin@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert admin_login.status_code == 200
        hdr_adm = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        # Step 1: Ingest 500 black cotton T-shirts enquiry & create USD 2,100.00 quote v1
        msg = client.post(
            "/v1/messages",
            headers=hdr_app,
            json={
                "channel": "web_chat",
                "external_id": "buyer-m5-01",
                "provider_message_id": "m5-msg-1",
                "thread_reference": "m5-thr-1",
                "buyer_timezone": "Asia/Dubai",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert msg.status_code == 202
        ticket_id = msg.json()["ticket_id"]

        detail1 = client.get(f"/v1/tickets/{ticket_id}", headers=hdr_app).json()
        q1_res = client.post(
            "/v1/quotes",
            headers=hdr_app,
            json={"ticket_id": ticket_id, "ticket_revision": detail1["revision"]},
        )
        assert q1_res.status_code == 201
        q1 = q1_res.json()
        assert q1["goods_subtotal"] == "2100.00"
        assert q1["quote_revision"] == 1

        # Double-click Approve on v1: both calls succeed, only 1 approval binding created
        app1 = client.post(
            f"/v1/quotes/{q1['id']}/approve",
            headers=hdr_app,
            json={"quote_revision": 1, "decision": "approve", "recipient": "buyer@m5.example"},
        )
        assert app1.status_code == 200
        assert app1.json()["status"] == "approved"
        snap_hash = app1.json()["approval_snapshot_hash"]
        assert isinstance(snap_hash, str) and len(snap_hash) == 64

        app1_repeat = client.post(
            f"/v1/quotes/{q1['id']}/approve",
            headers=hdr_app,
            json={"quote_revision": 1, "decision": "approve", "recipient": "buyer@m5.example"},
        )
        assert app1_repeat.status_code == 200
        assert app1_repeat.json()["approval_snapshot_hash"] == snap_hash

        # Step 2 (Acceptance 1): Change rate for TSH-BLK-220 M & L from 4.20 -> 4.40 BEFORE sending
        for sz in ("M", "L"):
            upd = client.post(
                "/v1/admin/products",
                headers=hdr_adm,
                json={
                    "sku": "TSH-BLK-220",
                    "product_name": "Black Cotton T-Shirt",
                    "colour": "black",
                    "material": "cotton",
                    "gsm": 220,
                    "size": sz,
                    "available_units": 500,
                    "unit_rate": "4.40",
                    "currency": "USD",
                    "rate_version": "2027-Q1-V2",
                },
            )
            assert upd.status_code == 201, upd.text

        # Attempting to Send v1 (USD 2,100) MUST fail validation, block approval, & draft USD 2,200
        stale_send = client.post(
            f"/v1/quotes/{q1['id']}/send",
            headers=hdr_app,
            json={"quote_revision": 1, "channel": "simulated_email"},
        )
        assert stale_send.status_code == 409, stale_send.text
        err_details = stale_send.json()["error"]["details"]
        assert err_details["revised_goods_subtotal"] == "2200.00"
        assert err_details["revised_quote_revision"] == 2

        detail_after_rate = client.get(f"/v1/tickets/{ticket_id}", headers=hdr_app).json()
        assert detail_after_rate["stage"] == "in_review"
        active_v2 = detail_after_rate["active_quote"]
        assert active_v2 is not None
        assert active_v2["quote_revision"] == 2
        assert active_v2["goods_subtotal"] == "2200.00"
        assert active_v2["status"] == "in_review"

        # Old v1 quote is invalidated and cannot be sent or re-approved
        v1_after = [q for q in detail_after_rate["quotes"] if q["quote_revision"] == 1][0]
        assert v1_after["is_valid"] is False
        assert v1_after["status"] == "invalidated"
        assert (
            client.post(
                f"/v1/quotes/{q1['id']}/approve",
                headers=hdr_app,
                json={"quote_revision": 1, "decision": "approve"},
            ).status_code
            == 409
        )

        # Step 3 (Acceptance 2): Approve v2 (USD 2,200) and double-click Send
        app2 = client.post(
            f"/v1/quotes/{active_v2['id']}/approve",
            headers=hdr_app,
            json={"quote_revision": 2, "decision": "approve", "recipient": "buyer@m5.example"},
        )
        assert app2.status_code == 200
        assert app2.json()["status"] == "approved"

        send2_first = client.post(
            f"/v1/quotes/{active_v2['id']}/send",
            headers=hdr_app,
            json={"quote_revision": 2, "channel": "simulated_email"},
        )
        assert send2_first.status_code == 200
        sim_id = send2_first.json()["delivery_simulation_id"]
        assert sim_id.startswith("sim_")

        send2_second = client.post(
            f"/v1/quotes/{active_v2['id']}/send",
            headers=hdr_app,
            json={"quote_revision": 2, "channel": "simulated_email"},
        )
        assert send2_second.status_code == 200
        assert send2_second.json()["delivery_simulation_id"] == sim_id

        # Verify approvals table & audit_events recorded exact transitions and ZERO double-sends
        sf = create_session_factory(engine)
        with sf() as session:
            approvals = session.scalars(select(Approval).order_by(Approval.created_at)).all()
            decisions = [a.decision for a in approvals]
            assert decisions == ["approved", "blocked", "approved", "sent"]
            assert all(a.actor_role == "approver" for a in approvals)
            assert all(bool(a.reason) for a in approvals)

            sent_events = session.scalars(
                select(AuditEvent).where(AuditEvent.event_type == "quote.sent")
            ).all()
            assert len(sent_events) == 1
