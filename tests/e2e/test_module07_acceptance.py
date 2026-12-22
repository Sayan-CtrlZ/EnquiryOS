"""Module 07 End-to-End Acceptance Tests (EnquiryOS_PRD.pdf Page 9).

Acceptance requirement:
A sales rep filters overdue quotes, opens one, schedules a reminder, and receives
a buyer reply before the due time. Verify that the pending reminder cancels
automatically and the Overview dashboard updates.
"""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import Quote, Ticket
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def test_module07_acceptance_overdue_reminder_cancelled_on_buyer_reply(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module07_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        rep_login = client.post(
            "/v1/auth/login",
            json={"email": "rep@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert rep_login.status_code == 200
        hdr_rep = {"Authorization": f"Bearer {rep_login.json()['access_token']}"}

        lead_login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert lead_login.status_code == 200
        hdr_lead = {"Authorization": f"Bearer {lead_login.json()['access_token']}"}

        health = client.get("/health").json()
        assert int(health["module"]) >= 7

        # Create, approve, and send a quote belonging to the sales rep
        ing = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "email",
                "external_id": "buyer@m7accept.example",
                "sender_name": "Noor Apparel",
                "provider_message_id": "m7-acc-1",
                "thread_reference": "m7-acc-thr-1",
                "buyer_timezone": "Asia/Dubai",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert ing.status_code == 202
        ticket_id = ing.json()["ticket_id"]

        d1 = client.get(f"/v1/tickets/{ticket_id}", headers=hdr_rep).json()
        q1 = client.post(
            "/v1/quotes",
            headers=hdr_rep,
            json={"ticket_id": ticket_id, "ticket_revision": d1["revision"]},
        ).json()
        client.post(
            f"/v1/quotes/{q1['id']}/approve",
            headers=hdr_lead,
            json={
                "quote_revision": 1,
                "decision": "approve",
                "recipient": "buyer@m7accept.example",
            },
        )
        send_res = client.post(
            f"/v1/quotes/{q1['id']}/send",
            headers=hdr_lead,
            json={"quote_revision": 1, "channel": "simulated_email"},
        )
        assert send_res.status_code == 200

        # Simulate elapsed >2 days since send so quote shows in Overdue queue
        with sf() as s:
            t_row = s.get(Ticket, uuid.UUID(ticket_id))
            q_row = s.get(Quote, uuid.UUID(q1["id"]))
            assert t_row is not None and q_row is not None
            past_ts = datetime.now(UTC) - timedelta(days=4)
            q_row.sent_at = past_ts
            t_row.due_date = past_ts.date()
            s.commit()

        # 1. Sales rep filters Overdue queue on Overview
        overdue_view = client.get("/v1/dashboard/overview?bucket=overdue", headers=hdr_rep).json()
        assert overdue_view["counts"]["overdue"] == 1
        assert overdue_view["items"][0]["id"] == ticket_id
        assert overdue_view["items"][0]["is_overdue"] is True

        # 2. Opens ticket & schedules follow-up reminder (2 business days, suggested reply only)
        rem_res = client.post(
            f"/v1/tickets/{ticket_id}/reminders",
            headers=hdr_rep,
            json={"quote_id": q1["id"], "business_days": 2},
        )
        assert rem_res.status_code == 201
        rem = rem_res.json()
        assert rem["status"] == "scheduled"
        assert rem["business_days_delay"] == 2
        assert "auto-send disabled" in rem["suggested_reply"].lower()

        ov_with_rem = client.get("/v1/dashboard/overview?bucket=overdue", headers=hdr_rep).json()
        assert ov_with_rem["items"][0]["active_reminder_count"] == 1

        # 3. Buyer replies before due time -> reminder automatically cancels & Overview updates!
        reply_res = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "email",
                "external_id": "buyer@m7accept.example",
                "provider_message_id": "m7-acc-reply-2",
                "thread_reference": "m7-acc-thr-1",
                "buyer_timezone": "Asia/Dubai",
                "text": "Thanks! Can we change the destination to Abu Dhabi please?",
            },
        )
        assert reply_res.status_code == 202

        rems_after = client.get(f"/v1/tickets/{ticket_id}/reminders", headers=hdr_rep).json()
        assert len(rems_after) == 1
        assert rems_after[0]["status"] == "cancelled"
        assert "replied" in (rems_after[0]["cancel_reason"] or "").lower()

        ov_after = client.get("/v1/dashboard/overview", headers=hdr_rep).json()
        row_after = next(r for r in ov_after["items"] if r["id"] == ticket_id)
        assert row_after["active_reminder_count"] == 0
        assert row_after["next_reminder_at"] is None
