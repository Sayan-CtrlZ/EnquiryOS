"""Voice note & call transcription using faster-whisper plus uncertain-number flagging."""

import contextlib
import math
import os
import re
import tempfile
from dataclasses import dataclass, field
from typing import Any

from apps.api.config import Settings

_HINGLISH_MARKERS: frozenset[str] = frozenset(
    {
        "chahiye",
        "bhai",
        "bhej",
        "kardo",
        "karo",
        "sau",
        "hazaar",
        "hazar",
        "lagbhag",
        "karib",
        "kareeb",
        "pehle",
        "tak",
        "kaala",
        "kala",
        "neela",
        "sahi",
    }
)

_HINDI_NUMBER_RE = re.compile(
    r"\b(?:ek|do|teen|char|paanch|panch|chhe|saat|aath|nau|das|bees|pachas|pachaas|dedh|dhai)"
    r"(?:\s+(?:sau|hazaar|hazar|lakh))?\b",
    re.IGNORECASE,
)
_RANGE_OR_APPROX_RE = re.compile(
    r"(?:(?:approx(?:imately)?|around|maybe|roughly|lagbhag|karib|kareeb|~)\s*\d+"
    r"(?:\s*(?:or|ya|-|to)\s*\d+)?|"
    r"\b\d+\s*(?:or|ya|-|to)\s*\d+\b|\b\d+\s*\?)",
    re.IGNORECASE,
)
_NUMBER_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

_WHISPER_MODEL_CACHE: dict[tuple[str, str], Any] = {}


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    """Timestamped speech segment preserving confidence score."""

    start_sec: float
    end_sec: float
    text: str
    confidence: float


@dataclass(frozen=True, slots=True)
class UncertainNumberFlag:
    """Flagged quantity, GSM, or numeric token needing human confirmation."""

    token: str
    context: str
    reason: str
    start_sec: float | None = None


@dataclass(frozen=True, slots=True)
class VoiceTranscriptionResult:
    """Normalized voice transcription output stored on Attachment."""

    status: str  # completed | failed
    transcript_text: str | None = None
    language: str | None = None
    segments: list[TranscriptSegment] = field(default_factory=list)
    uncertain_numbers: list[UncertainNumberFlag] = field(default_factory=list)
    error_message: str | None = None


def classify_spoken_language(text: str, whisper_language: str | None = None) -> str:
    """Distinguish English, Hindi (Devanagari), and code-switched Hinglish transcripts."""
    lowered = text.lower()
    tokens = set(re.findall(r"[a-z]+", lowered))
    has_devanagari = bool(_DEVANAGARI_RE.search(text))
    hinglish_hits = len(tokens & _HINGLISH_MARKERS)

    if has_devanagari and tokens:
        return "hinglish"
    if has_devanagari:
        return "hi"
    if hinglish_hits >= 1:
        return "hinglish"
    if whisper_language and whisper_language.lower() in {"hi", "en", "hinglish"}:
        return whisper_language.lower()
    return "en"


def detect_uncertain_numbers(
    text: str,
    segments: list[TranscriptSegment] | None = None,
) -> list[UncertainNumberFlag]:
    """Identify ambiguous ranges, Hindi/Hinglish spoken numerals, or low-confidence numbers."""
    flags: list[UncertainNumberFlag] = []
    seen: set[tuple[str, str]] = set()

    for match in _RANGE_OR_APPROX_RE.finditer(text):
        tok = match.group(0).strip()
        key = ("approx", tok.lower())
        if key not in seen:
            seen.add(key)
            flags.append(
                UncertainNumberFlag(
                    token=tok,
                    context=text[max(0, match.start() - 25) : match.end() + 25].strip(),
                    reason="Approximate or ambiguous numeric phrase in voice transcript",
                )
            )

    for match in _HINDI_NUMBER_RE.finditer(text):
        tok = match.group(0).strip()
        if (
            tok.lower() in {"ek", "do", "to"}
            and "sau" not in tok.lower()
            and "hazaar" not in tok.lower()
        ):
            continue
        key = ("hindi_num", tok.lower())
        if key not in seen:
            seen.add(key)
            flags.append(
                UncertainNumberFlag(
                    token=tok,
                    context=text[max(0, match.start() - 25) : match.end() + 25].strip(),
                    reason="Spoken Hindi/Hinglish numeral requires staff confirmation",
                )
            )

    for seg in segments or []:
        if seg.confidence < 0.72:
            for num_match in _NUMBER_TOKEN_RE.finditer(seg.text):
                tok = num_match.group(0)
                key = ("low_conf", tok)
                if key not in seen:
                    seen.add(key)
                    flags.append(
                        UncertainNumberFlag(
                            token=tok,
                            context=seg.text.strip(),
                            reason=(
                                f"Low STT confidence ({seg.confidence:.2f}) at "
                                f"{seg.start_sec:.1f}s-{seg.end_sec:.1f}s"
                            ),
                            start_sec=seg.start_sec,
                        )
                    )

    return flags


def _get_whisper_model(model_size: str, compute_type: str) -> Any:
    cache_key = (model_size, compute_type)
    model = _WHISPER_MODEL_CACHE.get(cache_key)
    if model is None:
        from faster_whisper import WhisperModel

        model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
        _WHISPER_MODEL_CACHE[cache_key] = model
    return model


def transcribe_audio_attachment(
    *,
    raw_bytes: bytes,
    filename: str,
    settings: Settings,
    simulate_failure: bool = False,
    mock_transcript: str | None = None,
    mock_language: str | None = None,
    mock_confidence: float | None = None,
) -> VoiceTranscriptionResult:
    """Transcribe voice bytes via faster-whisper or offline deterministic mock mode."""
    if simulate_failure:
        return VoiceTranscriptionResult(
            status="failed",
            error_message=(
                "Simulated audio transcription failure; original recording retained for "
                "manual staff review."
            ),
        )

    if mock_transcript is not None and mock_transcript.strip():
        cleaned = mock_transcript.strip()
        conf = mock_confidence if mock_confidence is not None else 0.92
        lang = classify_spoken_language(cleaned, whisper_language=mock_language)
        segments = [
            TranscriptSegment(
                start_sec=0.0,
                end_sec=4.5,
                text=cleaned,
                confidence=conf,
            )
        ]
        uncertain = detect_uncertain_numbers(cleaned, segments)
        return VoiceTranscriptionResult(
            status="completed",
            transcript_text=cleaned,
            language=lang,
            segments=segments,
            uncertain_numbers=uncertain,
        )

    if settings.stt_backend == "mock":
        # Check for simple embedded UTF-8 transcript hint in test WAV metadata chunks
        lower_name = filename.lower()
        if "hinglish" in lower_name:
            text = (
                "Haan bhai, 500 black cotton T-shirts 220 GSM chahiye Dubai ke liye, "
                "200 M aur 300 L plain before 15 January 2027."
            )
        elif "hindi" in lower_name:
            text = "हमें दुबई के लिए पांच सौ काली कॉटन टी-शर्ट 220 जीएसएम चाहिए।"
        else:
            text = (
                "Please quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                "plain, delivered to Dubai before 15 January 2027."
            )
        lang = classify_spoken_language(text, whisper_language=mock_language)
        segments = [
            TranscriptSegment(start_sec=0.0, end_sec=3.8, text=text, confidence=0.94)
        ]
        uncertain = detect_uncertain_numbers(text, segments)
        return VoiceTranscriptionResult(
            status="completed",
            transcript_text=text,
            language=lang,
            segments=segments,
            uncertain_numbers=uncertain,
        )

    suffix = os.path.splitext(filename)[1] or ".wav"
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        model = _get_whisper_model(settings.whisper_model_size, settings.whisper_compute_type)
        raw_segments, info = model.transcribe(tmp_path, vad_filter=True)
        whisper_segments: list[TranscriptSegment] = []
        parts: list[str] = []
        for seg in raw_segments:
            avg_lp = getattr(seg, "avg_logprob", -0.2)
            conf = max(0.0, min(1.0, math.exp(float(avg_lp))))
            seg_text = str(seg.text).strip()
            if seg_text:
                parts.append(seg_text)
                whisper_segments.append(
                    TranscriptSegment(
                        start_sec=round(float(seg.start), 2),
                        end_sec=round(float(seg.end), 2),
                        text=seg_text,
                        confidence=round(conf, 3),
                    )
                )
        full_text = " ".join(parts).strip()
        if not full_text:
            return VoiceTranscriptionResult(
                status="failed",
                error_message="Speech recognition produced empty transcript; review manually.",
            )
        detected_lang = classify_spoken_language(
            full_text, whisper_language=getattr(info, "language", None)
        )
        uncertain = detect_uncertain_numbers(full_text, whisper_segments)
        return VoiceTranscriptionResult(
            status="completed",
            transcript_text=full_text,
            language=detected_lang,
            segments=whisper_segments,
            uncertain_numbers=uncertain,
        )
    except Exception as exc:
        return VoiceTranscriptionResult(
            status="failed",
            error_message=f"faster-whisper transcription error: {type(exc).__name__}",
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            with contextlib.suppress(OSError):
                os.remove(tmp_path)
