"""Unit tests for Module 06 email parsing, Whisper STT language/numbers, media scan & HMAC."""

import hashlib
import hmac
import io
import wave

import pytest
from apps.api.config import Settings
from apps.api.enquiries.errors import DomainValidationError, UnauthorizedError
from apps.api.integrations.channels.email_adapter import (
    EmailInboundPayload,
    detect_email_auto_reply_or_loop,
    split_quoted_reply_and_signature,
)
from apps.api.integrations.channels.voice import (
    TranscriptSegment,
    classify_spoken_language,
    detect_uncertain_numbers,
    transcribe_audio_attachment,
)
from apps.api.integrations.channels.whatsapp import verify_whatsapp_signature
from apps.api.knowledge.storage import validate_and_scan_attachment


def _minimal_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 400)
    return buf.getvalue()


def test_email_strips_quoted_reply_and_signature_but_keeps_forwarded_body() -> None:
    raw = (
        "Please quote asap.\n"
        "---------- Forwarded message ---------\n"
        "From: buyer@example.com\n"
        "Subject: T-Shirt Enquiry\n\n"
        "Need 500 black cotton T-shirts 220 GSM delivered to Dubai.\n\n"
        "On Mon, 22 Dec 2026, Sales wrote:\n"
        "> Old 300 unit quote\n\n"
        "-- \n"
        "Regards,\n"
        "Alex\n"
    )
    clean, quoted = split_quoted_reply_and_signature(raw)
    assert "500 black cotton T-shirts 220 GSM" in clean
    assert "Old 300 unit quote" not in clean
    assert quoted is not None
    assert "Old 300 unit quote" in quoted


def test_email_auto_reply_and_loop_detection() -> None:
    auto_payload = EmailInboundPayload(
        from_email="buyer@example.com",
        subject="Out of Office: Re: Quote",
        message_id="msg-auto-1",
        body_text="I am away on leave.",
        headers={"Auto-Submitted": "auto-replied"},
    )
    assert detect_email_auto_reply_or_loop(auto_payload) is not None

    loop_payload = EmailInboundPayload(
        from_email="sales@enquiryos.example",
        subject="Quote Update",
        message_id="msg-loop-1",
        body_text="Following up.",
    )
    reason = detect_email_auto_reply_or_loop(
        loop_payload, organisation_mailbox="sales@enquiryos.example"
    )
    assert reason is not None and "loop" in reason.lower()


def test_voice_multilingual_english_hindi_hinglish_and_uncertain_numbers() -> None:
    en = transcribe_audio_attachment(
        raw_bytes=_minimal_wav_bytes(),
        filename="voice_en.wav",
        settings=Settings(stt_backend="mock"),
    )
    assert en.status == "completed"
    assert en.language == "en"
    assert en.uncertain_numbers == []

    hi_text = "हमें पांच सौ काली टी-शर्ट 220 जीएसएम चाहिए।"
    assert classify_spoken_language(hi_text) == "hi"

    hinglish_text = "Bhai lagbhag 500 or 600 black T-shirts 220 GSM chahiye, paanch sau pcs"
    assert classify_spoken_language(hinglish_text) == "hinglish"
    flags = detect_uncertain_numbers(
        hinglish_text,
        [TranscriptSegment(start_sec=0.0, end_sec=3.0, text=hinglish_text, confidence=0.55)],
    )
    assert any("500 or 600" in f.token for f in flags)
    assert any("paanch sau" in f.token.lower() for f in flags)


def test_attachment_scanner_accepts_media_and_blocks_executables() -> None:
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    name, ext, mime, _, media_type = validate_and_scan_attachment(
        filename="../../sample.png",
        content_type="image/png",
        raw_bytes=png_bytes,
        max_bytes=1024 * 1024,
        is_fabric_sample=True,
    )
    assert name == "sample.png"
    assert ext == ".png"
    assert mime == "image/png"
    assert media_type == "fabric_sample"

    with pytest.raises(DomainValidationError):
        validate_and_scan_attachment(
            filename="evil.png",
            content_type="image/png",
            raw_bytes=b"MZ\x90\x00evil",
            max_bytes=1024 * 1024,
        )


def test_whatsapp_hmac_signature_verification() -> None:
    body = b'{"wa_id":"+971500001111","provider_message_id":"wa-1","text":"hi"}'
    secret = "wh-secret-test"
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_whatsapp_signature(raw_body=body, signature_header=sig, app_secret=secret)
    with pytest.raises(UnauthorizedError):
        verify_whatsapp_signature(
            raw_body=body, signature_header="sha256=deadbeef", app_secret=secret
        )
