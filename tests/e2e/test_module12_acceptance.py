"""Module 12 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 14).

Verifies pilot owner can:
1. Disable all outbound sends via instant kill switch (holding live sends in manual queue).
2. Recover a quarantined failed DLQ job cleanly and clear readiness alerts.
3. Trace every line, stock/rate snapshot, buyer evidence span & citation of a quote.
4. Rehearse isolated backup restoration verifying ticket, quote & audit integrity.
5. Log/resolve unresolved pilot issues with named owners & trigger manual revert.
"""

from __future__ import annotations

from pathlib import Path

from apps.api.config import PROJECT_ROOT, Settings
from apps.api.main import create_app
from apps.api.scalability.resilience import record_acknowledged_job
from db.base import Base
from db.seed import DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def _auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module12_acceptance_pilot_controls_dlq_recovery_trace_and_backup_drill(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module12_acceptance.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+pysqlite:///{db_file.as_posix()}",
        model_provider="mock",
        rag_backend="deterministic",
        enable_external_sends=True,
        gmail_client_id="cid",
        gmail_client_secret="csec",
        gmail_refresh_token="rtok",
        local_storage_dir=tmp_path / "storage",
        products_csv_path=PROJECT_ROOT / "fixtures" / "products.csv",
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    with sf() as session:
        seed_default_workspace(session, settings.products_csv_path, dev_password="dev-password-123")
        # Create one quarantined DLQ job for pilot owner recovery test
        dlq_job, _ = record_acknowledged_job(
            session,
            organisation_id=DEFAULT_ORGANISATION_ID,
            job_id="job_pilot_dlq_01",
            task_name="enquiryos.process_media_job",
            queue_name="dlq",
            idempotency_key="pilot-dlq-01",
            max_attempts=3,
        )
        dlq_job.status = "failed"
        dlq_job.attempt_count = 3
        dlq_job.last_backoff_ms = 42
        dlq_job.failure_reason = "Quarantined after S3_UNAVAILABLE_503"
        session.commit()

    app = create_app(settings=settings, db_engine=engine, auto_seed=False)
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert int(health["module"]) >= 12

        hdr_admin = _auth_header(client, "admin@enquiryos.local", "dev-password-123")
        hdr_approver = _auth_header(client, "lead@enquiryos.local", "dev-password-123")
        hdr_rep = _auth_header(client, "rep@enquiryos.local", "dev-password-123")

        # 1) Turn on limited_approved_sends briefly, then engage instant Kill Switch
        arm = client.patch(
            "/v1/pilot/controls",
            headers=hdr_admin,
            json={"rollout_stage": "limited_approved_sends", "kill_switch_active": False},
        )
        assert arm.status_code == 200
        assert arm.json()["external_sends_permitted"] is True

        killed = client.post(
            "/v1/pilot/kill-switch",
            headers=hdr_admin,
            json={
                "reason": "Pilot supervisor paused external sends pre-check",
                "revert_to_manual": True,
            },
        )
        assert killed.status_code == 200
        assert killed.json()["kill_switch_active"] is True
        assert killed.json()["rollout_stage"] == "manual_revert"
        assert killed.json()["external_sends_permitted"] is False

        # Channel status confirms external sends are blocked even with env flag set
        ch_stat = client.get("/v1/channels/status", headers=hdr_rep).json()
        assert ch_stat["external_sends_enabled"] is False

        # 2) Run a full enquiry -> quote -> approval -> email send (held safely in manual_queue)
        msg_res = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "email",
                "external_id": "pilot-buyer@textile.local",
                "sender_name": "Pilot Textile Buyer",
                "provider_message_id": "pilot-msg-101",
                "thread_reference": "pilot-thr-101",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
                "buyer_timezone": "Asia/Dubai",
            },
        )
        assert msg_res.status_code == 202, msg_res.text
        ticket_id = msg_res.json()["ticket_id"]

        t_detail = client.get(f"/v1/tickets/{ticket_id}", headers=hdr_rep).json()
        quote_id: str
        if t_detail.get("quotes"):
            quote_id = t_detail["quotes"][0]["id"]
        else:
            q_res = client.post(
                "/v1/quotes",
                headers=hdr_rep,
                json={"ticket_id": ticket_id, "ticket_revision": t_detail["revision"]},
            )
            assert q_res.status_code == 201, q_res.text
            quote_id = q_res.json()["id"]

        app_res = client.post(
            f"/v1/quotes/{quote_id}/approve",
            headers=hdr_approver,
            json={
                "quote_revision": 1,
                "decision": "approve",
                "recipient": "pilot-buyer@textile.local",
                "terms_summary": "Pilot trace check",
            },
        )
        assert app_res.status_code == 200, app_res.text

        # Attempt live email send -> kill switch holds it in manual_queue!
        send_res = client.post(
            f"/v1/quotes/{quote_id}/send",
            headers=hdr_approver,
            json={
                "quote_revision": 1,
                "channel": "email",
                "idempotency_key": "pilot-send-101",
            },
        )
        assert send_res.status_code == 200, send_res.text
        assert send_res.json()["outbox_status"] == "manual_queue"

        # 3) Trace every line, stock/rate snapshot & evidence behind the quote
        trace = client.get(f"/v1/pilot/quotes/{quote_id}/trace", headers=hdr_approver)
        assert trace.status_code == 200, trace.text
        tr = trace.json()
        assert tr["quote_id"] == quote_id
        assert len(tr["lines"]) >= 1
        assert all(ln["rate_version"] for ln in tr["lines"])
        assert len(tr["approvals"]) >= 1
        assert len(tr["outbox_records"]) >= 1
        assert tr["outbox_records"][0]["status"] == "manual_queue"

        # 4) Recover quarantined DLQ failed job and confirm readiness alerts clear
        readiness_before = client.get("/v1/pilot/readiness", headers=hdr_approver).json()
        assert readiness_before["quarantined_dlq_jobs"] == 1
        rec_res = client.post("/v1/pilot/jobs/job_pilot_dlq_01/recover", headers=hdr_approver)
        assert rec_res.status_code == 200
        assert rec_res.json()["status"] == "completed"
        assert rec_res.json()["queue_name"] == "media"
        readiness_after = client.get("/v1/pilot/readiness", headers=hdr_approver).json()
        assert readiness_after["quarantined_dlq_jobs"] == 0

        # 5) Rehearse isolated backup restoration verifying ticket, quote & audit integrity
        bkp = client.post("/v1/pilot/backup-restore-rehearsal", headers=hdr_admin)
        assert bkp.status_code == 201, bkp.text
        bkp_data = bkp.json()
        assert bkp_data["passed"] is True
        assert bkp_data["tickets_verified"] >= 1
        assert bkp_data["quotes_verified"] >= 1
        assert bkp_data["audit_events_verified"] >= 1
        assert len(bkp_data["checksum_sha256"]) == 64

        # 6) Log & resolve unresolved pilot issues with named owners
        iss = client.post(
            "/v1/pilot/issues",
            headers=hdr_approver,
            json={
                "issue_key": "PLT-101",
                "title": "Confirm freight disclaimer placement on WhatsApp manual drafts",
                "severity": "medium",
                "category": "ux",
                "owner_name": "Nadia Al-Hashimi",
                "owner_role": "admin",
            },
        )
        assert iss.status_code == 201
        assert iss.json()["owner_name"] == "Nadia Al-Hashimi"

        rev = client.patch(
            "/v1/pilot/issues/PLT-101",
            headers=hdr_approver,
            json={"status": "resolved", "resolution_note": "Verified on mobile draft view"},
        )
        assert rev.status_code == 200
        assert rev.json()["status"] == "resolved"
        assert len(client.get("/v1/pilot/issues", headers=hdr_approver).json()) >= 1

        # Trigger automatic revert workflow for anomalous event
        rev_trig = client.post(
            "/v1/pilot/revert-trigger",
            headers=hdr_approver,
            json={
                "trigger_type": "duplicate_delivery",
                "description": "Drill test: verify instant revert on anomalous duplicate alert",
                "owner_name": "Tariq Al-Mansoor",
                "owner_role": "approver",
            },
        )
        assert rev_trig.status_code == 200
        assert rev_trig.json()["control"]["kill_switch_active"] is True
        assert rev_trig.json()["control"]["rollout_stage"] == "manual_revert"
        assert rev_trig.json()["issue"]["owner_name"] == "Tariq Al-Mansoor"
