"""Module 06 End-to-End Acceptance Tests (EnquiryOS_PRD.pdf Page 8).

Acceptance criteria:
1. Send a voice note with an attached reference image, then forward the same request
   via email. System suggests a cross-channel match; staff confirms merge ->
   ONE unified ticket with all original media/attachments, full voice transcript,
   and NO double-counted quantity (USD 2,100.00 quote, not 1,000 units / USD 4,200).
2. A simulated transcription failure leaves the ticket open for manual staff review
   without losing the original audio file.
"""

import io
import wave
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.session import create_db_engine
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


def test_module06_acceptance_voice_image_plus_forwarded_email_merge_and_stt_failure(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "module06_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    settings = Settings(
        model_provider="mock",
        stt_backend="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

        health = client.get("/health").json()
        assert int(health["module"]) >= 6

        # Part A: Voice note + reference image
        audio_bytes = _wav_bytes()
        audio_upload = client.post(
            "/v1/attachments",
            headers=hdr,
            files={"file": ("buyer_voice_note.wav", audio_bytes, "audio/wav")},
            data={
                "mock_transcript": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                )
            },
        )
        assert audio_upload.status_code == 201
        audio_att = audio_upload.json()
        assert audio_att["transcription_status"] == "completed"
        assert "500 black cotton T-shirts" in audio_att["transcript_text"]

        image_upload = client.post(
            "/v1/attachments",
            headers=hdr,
            files={"file": ("shirt_reference.png", _PNG_1X1, "image/png")},
        )
        assert image_upload.status_code == 201
        image_att = image_upload.json()
        assert image_att["media_type"] == "image"

        voice_msg = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "voice",
                "external_id": "+971509998877",
                "sender_name": "Raza Traders",
                "provider_message_id": "voice-msg-01",
                "thread_reference": "voice-thr-01",
                "text": "Voice enquiry note attached.",
                "file_ids": [audio_att["id"], image_att["id"]],
                "buyer_timezone": "Asia/Dubai",
            },
        )
        assert voice_msg.status_code == 202
        voice_ticket_id = voice_msg.json()["ticket_id"]

        # Forward exact same request via Email -> suggests cross-channel match
        email_fwd = client.post(
            "/v1/channels/email/inbound",
            headers=hdr,
            json={
                "from_email": "raza@traders.example",
                "from_name": "Raza Traders",
                "subject": "Fwd: Fabric Quote",
                "message_id": "eml-fwd-01",
                "gmail_thread_id": "gmail-thr-01",
                "body_text": (
                    "Forwarding our request below.\n\n"
                    "---------- Forwarded message ---------\n"
                    "From: Raza <raza@traders.example>\n"
                    "Subject: Quote Request\n\n"
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?\n\n"
                    "-- \n"
                    "Sent from my iPhone"
                ),
            },
        )
        assert email_fwd.status_code == 202
        email_body = email_fwd.json()
        assert email_body["ignored"] is False
        assert email_body["quoted_text_separated"] is True
        email_ticket_id = email_body["ticket_id"]
        assert email_ticket_id != voice_ticket_id
        assert email_body["suggested_match_ticket_id"] == voice_ticket_id

        # Staff confirms cross-channel merge on the forwarded email ticket
        email_detail = client.get(f"/v1/tickets/{email_ticket_id}", headers=hdr).json()
        merged = client.patch(
            f"/v1/tickets/{email_ticket_id}",
            headers=hdr,
            json={
                "expected_revision": email_detail["revision"],
                "merge_action": "confirm",
            },
        )
        assert merged.status_code == 200
        unified = merged.json()

        # Verify: ONE unified ticket with all originals, transcript, & NO double counting
        assert unified["id"] == voice_ticket_id
        assert unified["fields"]["requested_total_units"] == 500
        assert unified["fields"]["quantities_by_size"] == {"M": 200, "L": 300}
        assert len(unified["messages"]) == 2
        assert {m["channel"] for m in unified["messages"]} == {"voice", "email"}
        assert len(unified["attachments"]) == 2
        att_names = {a["filename"] for a in unified["attachments"]}
        assert att_names == {"buyer_voice_note.wav", "shirt_reference.png"}
        audio_on_ticket = next(a for a in unified["attachments"] if a["media_type"] == "audio")
        assert "500 black cotton T-shirts" in (audio_on_ticket["transcript_text"] or "")

        # Verify original audio & reference image remain downloadable
        assert (
            client.get(f"/v1/attachments/{audio_att['id']}/download", headers=hdr).content
            == audio_bytes
        )
        assert (
            client.get(f"/v1/attachments/{image_att['id']}/download", headers=hdr).content
            == _PNG_1X1
        )

        # Quote reflects 500 units (USD 2,100.00), never 1,000 units (USD 4,200.00)
        quote_res = client.post(
            "/v1/quotes",
            headers=hdr,
            json={"ticket_id": unified["id"], "ticket_revision": unified["revision"]},
        )
        assert quote_res.status_code == 201
        assert quote_res.json()["goods_subtotal"] == "2100.00"

        # Closed source ticket check
        closed_source = client.get(f"/v1/tickets/{email_ticket_id}", headers=hdr).json()
        assert closed_source["stage"] == "closed"

        # Part B: Simulated transcription failure keeps ticket open & audio preserved
        failed_audio = client.post(
            "/v1/attachments",
            headers=hdr,
            files={"file": ("broken_note.wav", audio_bytes, "audio/wav")},
            data={"simulate_transcription_failure": "true"},
        )
        assert failed_audio.status_code == 201
        failed_att = failed_audio.json()
        assert failed_att["transcription_status"] == "failed"

        failed_msg = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "voice",
                "external_id": "+971500001234",
                "provider_message_id": "voice-fail-01",
                "text": "Voice recording received.",
                "file_ids": [failed_att["id"]],
            },
        )
        assert failed_msg.status_code == 202
        fail_ticket_id = failed_msg.json()["ticket_id"]

        fail_detail = client.get(f"/v1/tickets/{fail_ticket_id}", headers=hdr).json()
        assert fail_detail["stage"] == "clarifying"
        assert fail_detail["messages"][0]["processing_status"] == "manual_review_required"
        assert len(fail_detail["attachments"]) == 1
        assert fail_detail["attachments"][0]["transcription_status"] == "failed"
        assert any(i["code"] == "AUDIO_TRANSCRIPTION_FAILED" for i in fail_detail["issues"])
        dl_failed = client.get(
            f"/v1/attachments/{failed_att['id']}/download", headers=hdr
        )
        assert dl_failed.status_code == 200
        assert dl_failed.content == audio_bytes
