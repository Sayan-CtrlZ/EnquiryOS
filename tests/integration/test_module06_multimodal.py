"""Integration tests for WebChat SSE, Email loops, WhatsApp, Fabric Samples & Outbox."""

import base64
import hashlib
import hmac
import io
import json
import uuid
import wave
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import Membership, Organisation, User
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient

_PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
    b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 400)
    return buf.getvalue()


def test_webchat_sse_reconnect_without_duplicate_messages(tmp_path: Path) -> None:
    db_file = tmp_path / "m6_webchat.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

        sess_res = client.post(
            "/v1/channels/webchat/session",
            headers=hdr,
            json={"external_id": "web_buyer_01", "sender_name": "Nadia"},
        )
        assert sess_res.status_code == 201
        tok = sess_res.json()["conversation_token"]
        last_id_0 = sess_res.json()["last_event_id"]

        # Unauthenticated / bogus token rejected
        bad = client.post(
            "/v1/channels/webchat/messages",
            headers={"X-WebChat-Token": "invalid-token"},
            json={"provider_message_id": "wc-1", "text": "hello"},
        )
        assert bad.status_code == 401

        m1 = client.post(
            "/v1/channels/webchat/messages",
            headers={"X-WebChat-Token": tok},
            json={
                "provider_message_id": "wc-msg-1",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert m1.status_code == 202
        ticket_id = m1.json()["ticket_id"]
        seq_after_m1 = m1.json()["last_event_id"]
        assert seq_after_m1 > last_id_0

        # Stream only events after session creation -> does not duplicate session.connected
        stream1 = client.get(
            "/v1/channels/webchat/stream",
            headers={"X-WebChat-Token": tok, "Last-Event-ID": str(last_id_0)},
        )
        assert stream1.status_code == 200
        assert "event: extraction.completed" in stream1.text
        assert "event: session.connected" not in stream1.text

        # Send follow-up message and reconnect from seq_after_m1
        m2 = client.post(
            "/v1/channels/webchat/messages",
            headers={"X-WebChat-Token": tok},
            json={"provider_message_id": "wc-msg-2", "text": "Update delivery to Sharjah"},
        )
        assert m2.status_code == 202
        assert m2.json()["ticket_id"] == ticket_id

        stream2 = client.get(
            f"/v1/channels/webchat/stream?last_event_id={seq_after_m1}",
            headers={"X-WebChat-Token": tok},
        )
        assert stream2.status_code == 200
        assert stream2.text.count("event: extraction.completed") == 1


def test_whatsapp_media_before_process_and_outbox_manual_and_reconcile(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "m6_wa_outbox.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    secret = "wa-test-secret"
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
        whatsapp_app_secret=secret,
        gmail_mailbox_address="inbox@enquiryos.example",
    )

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Email auto-reply ignored cleanly
        auto = client.post(
            "/v1/channels/email/inbound",
            headers=hdr,
            json={
                "from_email": "buyer@example.com",
                "subject": "Automatic reply: OOO",
                "message_id": "eml-ooo-1",
                "body_text": "Out of office until Monday.",
                "headers": {"Auto-Submitted": "auto-replied"},
            },
        )
        assert auto.status_code == 202
        assert auto.json()["ignored"] is True

        # Signed WhatsApp message with physical fabric sample
        wa_payload = {
            "wa_id": "+971501234567",
            "sender_name": "Kareem",
            "provider_message_id": "wa-msg-100",
            "thread_reference": "wa-thr-100",
            "text": (
                "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                "plain, delivered to Dubai before 15 January 2027?"
            ),
            "media_items": [
                {
                    "filename": "swatch_sample.png",
                    "content_type": "image/png",
                    "content_base64": base64.b64encode(_PNG_1X1).decode(),
                    "is_fabric_sample": True,
                }
            ],
        }
        raw_json = json.dumps(wa_payload).encode("utf-8")
        sig = "sha256=" + hmac.new(secret.encode(), raw_json, hashlib.sha256).hexdigest()

        # Bad signature blocked
        bad_wa = client.post(
            "/v1/channels/whatsapp/webhook",
            headers={
                **hdr,
                "X-Hub-Signature-256": "sha256=invalid",
                "Content-Type": "application/json",
            },
            content=raw_json,
        )
        assert bad_wa.status_code == 401

        # Deliver same signed webhook 5 times -> single ticket & deduplicated
        ticket_id = ""
        job_id = ""
        for idx in range(5):
            ok_wa = client.post(
                "/v1/channels/whatsapp/webhook",
                headers={**hdr, "X-Hub-Signature-256": sig, "Content-Type": "application/json"},
                content=raw_json,
            )
            assert ok_wa.status_code == 202
            if idx == 0:
                ticket_id = ok_wa.json()["ticket_id"]
                job_id = ok_wa.json()["job_id"]
                assert ok_wa.json()["deduplicated"] is False
            else:
                assert ok_wa.json()["ticket_id"] == ticket_id
                assert ok_wa.json()["job_id"] == job_id
                assert ok_wa.json()["deduplicated"] is True

        detail = client.get(f"/v1/tickets/{ticket_id}", headers=hdr).json()
        assert len(detail["attachments"]) == 1
        sample_att = detail["attachments"][0]
        assert sample_att["media_type"] == "fabric_sample"
        assert sample_att["confirmation_required"] is True

        # Cannot quote until physical fabric sample composition & GSM confirmed
        blocked_quote = client.post(
            "/v1/quotes",
            headers=hdr,
            json={"ticket_id": ticket_id, "ticket_revision": detail["revision"]},
        )
        assert blocked_quote.status_code == 422
        assert "composition and GSM" in blocked_quote.json()["error"]["message"]

        # Staff confirms sample metadata -> quote creation succeeds
        conf = client.patch(
            f"/v1/attachments/{sample_att['id']}/sample",
            headers=hdr,
            json={
                "sample_id": "SMP-2026-09",
                "storage_location": "Rack A / Shelf 3",
                "staff_notes": "Verified combed cotton 220 GSM",
                "gsm_confirmed": True,
                "composition_confirmed": True,
            },
        )
        assert conf.status_code == 200
        assert conf.json()["gsm_confirmed"] is True

        detail2 = client.get(f"/v1/tickets/{ticket_id}", headers=hdr).json()
        q = client.post(
            "/v1/quotes",
            headers=hdr,
            json={"ticket_id": ticket_id, "ticket_revision": detail2["revision"]},
        ).json()
        app_q = client.post(
            f"/v1/quotes/{q['id']}/approve",
            headers=hdr,
            json={"quote_revision": 1, "decision": "approve", "recipient": "+971501234567"},
        ).json()
        assert app_q["status"] == "approved"

        # Offline Gmail channel -> held in manual_queue
        manual_send = client.post(
            f"/v1/quotes/{q['id']}/send",
            headers=hdr,
            json={
                "quote_revision": 1,
                "channel": "gmail",
                "idempotency_key": "manual-test-key",
            },
        )
        assert manual_send.status_code == 200
        assert manual_send.json()["outbox_status"] == "manual_queue"

        # Simulate timeout on simulator channel -> requires reconcile before retry
        timeout_send = client.post(
            f"/v1/quotes/{q['id']}/send",
            headers=hdr,
            json={
                "quote_revision": 1,
                "channel": "simulated_email",
                "idempotency_key": "timeout-test-key",
                "simulate_timeout": True,
            },
        )
        assert timeout_send.status_code == 200
        assert timeout_send.json()["outbox_status"] == "unknown_reconcile"
        outbox_id = timeout_send.json()["outbox_id"]

        # Retry BEFORE reconcile blocked with 409
        blocked_retry = client.post(f"/v1/outbox/{outbox_id}/dispatch", headers=hdr, json={})
        assert blocked_retry.status_code == 409

        # Reconcile confirming provider sent -> marks sent without double-send
        reconciled = client.post(
            f"/v1/outbox/{outbox_id}/reconcile",
            headers=hdr,
            json={"provider_confirmed_sent": True, "provider_message_id": "sim_verified_99"},
        )
        assert reconciled.status_code == 200
        assert reconciled.json()["status"] == "sent"
        assert reconciled.json()["attempts"] == 1


def test_cross_tenant_isolation_on_attachments_and_outbox(tmp_path: Path) -> None:
    db_file = tmp_path / "m6_isolation.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    from apps.api.auth.passwords import hash_password

    with sf() as session:
        org_b = Organisation(slug="org-b-m6", name="Supplier B", default_timezone="UTC")
        session.add(org_b)
        session.flush()
        user_b = User(
            id=uuid.uuid4(),
            organisation_id=org_b.id,
            email="lead_b@m6.local",
            full_name="Lead B",
            role="approver",
            password_hash=hash_password("pass-b-123"),
        )
        session.add(user_b)
        session.flush()
        session.add(
            Membership(
                user_id=user_b.id,
                organisation_id=org_b.id,
                role="approver",
                can_approve_quotes=True,
                is_active=True,
            )
        )
        session.commit()

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        tok_a = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        ).json()["access_token"]
        tok_b = client.post(
            "/v1/auth/login",
            json={"email": "lead_b@m6.local", "password": "pass-b-123"},
        ).json()["access_token"]

        att = client.post(
            "/v1/attachments",
            headers={"Authorization": f"Bearer {tok_a}"},
            files={"file": ("voice.wav", _wav_bytes(), "audio/wav")},
        )
        assert att.status_code == 201
        att_id = att.json()["id"]

        cross_dl = client.get(
            f"/v1/attachments/{att_id}/download",
            headers={"Authorization": f"Bearer {tok_b}"},
        )
        assert cross_dl.status_code == 404
