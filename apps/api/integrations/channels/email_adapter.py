"""Email / Gmail channel adapter: OAuth metadata, quoted reply stripping & loop guards."""

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from apps.api.config import Settings
from apps.api.integrations.channels.base import NormalizedInboundEvent

_REPLY_SPLIT_RE = re.compile(
    r"(?:\r?\n\s*On\s+.+?wrote:\s*\r?\n|\r?\n\s*-{2,}\s*Original Message\s*-{2,}\s*\r?\n)",
    re.IGNORECASE | re.DOTALL,
)
_SIGNATURE_SPLIT_RE = re.compile(
    r"\r?\n(?:\s*--\s*\r?\n|\s*(?:Best regards|Warm regards|Regards|Kind regards|"
    r"Thanks and regards|Thanks & regards|Sincerely),?\s*\r?\n|"
    r"\s*Sent from my (?:iPhone|iPad|Android|Pixel)\b)",
    re.IGNORECASE,
)
_FORWARD_HEADER_RE = re.compile(
    r"-{4,}\s*Forwarded message\s*-{4,}|Begin forwarded message:",
    re.IGNORECASE,
)
_FORWARD_META_LINE_RE = re.compile(
    r"^(?:From|Date|Sent|Subject|To|Cc):\s*.*$",
    re.IGNORECASE,
)
_AUTO_SUBJECT_RE = re.compile(
    r"\b(?:automatic reply|auto[- ]?reply|out of office|ooo|undeliverable|"
    r"delivery status notification|mailer-daemon)\b",
    re.IGNORECASE,
)


class EmailInboundPayload(BaseModel):
    """Normalized inbound Gmail/SMTP webhook payload."""

    from_email: str = Field(min_length=3, max_length=255)
    from_name: str | None = Field(default=None, max_length=200)
    to_email: str | None = Field(default=None, max_length=255)
    subject: str = Field(default="", max_length=500)
    message_id: str = Field(min_length=1, max_length=255)
    gmail_thread_id: str | None = Field(default=None, max_length=255)
    in_reply_to: str | None = Field(default=None, max_length=255)
    body_text: str = Field(min_length=1, max_length=25000)
    headers: dict[str, str] = Field(default_factory=dict)
    attachment_ids: list[str] = Field(default_factory=list)
    buyer_timezone: str | None = Field(default=None, max_length=64)
    reference_time: datetime | None = None
    provider: Literal["mock", "groq"] | None = None


def get_gmail_adapter_status(settings: Settings) -> dict[str, Any]:
    """Return scoped Gmail OAuth readiness metadata without exposing secret values."""
    oauth_ready = bool(
        settings.gmail_client_id.strip()
        and settings.gmail_client_secret.strip()
        and settings.gmail_refresh_token.strip()
    )
    return {
        "channel": "email",
        "provider": "gmail",
        "mode": "live_oauth" if oauth_ready else "simulated_webhook",
        "oauth_configured": oauth_ready,
        "mailbox_address": settings.gmail_mailbox_address.strip() or None,
        "scopes": [
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/gmail.send",
        ],
    }


def detect_email_auto_reply_or_loop(
    payload: EmailInboundPayload,
    *,
    organisation_mailbox: str = "",
) -> str | None:
    """Return a clear ignore reason for auto-replies or self-sent reply loops."""
    lowered_headers = {k.strip().lower(): v.strip().lower() for k, v in payload.headers.items()}

    auto_sub = lowered_headers.get("auto-submitted", "")
    if auto_sub and auto_sub != "no":
        return f"Ignored automated reply (Auto-Submitted: {auto_sub})."

    if lowered_headers.get("x-autoreply") in {"yes", "true", "1"}:
        return "Ignored automated reply (X-Autoreply header)."

    if lowered_headers.get("x-auto-response-suppress"):
        return "Ignored automated reply (X-Auto-Response-Suppress header)."

    if lowered_headers.get("precedence") in {"bulk", "auto_reply", "junk", "list"}:
        return f"Ignored bulk/auto email (Precedence: {lowered_headers['precedence']})."

    sender = payload.from_email.strip().lower()
    if organisation_mailbox and sender == organisation_mailbox.strip().lower():
        return f"Prevented reply loop: sender {sender} matches workspace mailbox."

    if (
        "mailer-daemon@" in sender
        or sender.startswith("noreply@")
        or sender.startswith("no-reply@")
    ):
        return f"Ignored automated system sender ({sender})."

    if _AUTO_SUBJECT_RE.search(payload.subject):
        return f"Ignored automated subject ({payload.subject[:80]})."

    return None


def split_quoted_reply_and_signature(raw_body: str) -> tuple[str, str | None]:
    """Separate active request text (including forwarded bodies) from reply chains & signatures."""
    working = raw_body.replace("\r\n", "\n").strip()
    quoted_parts: list[str] = []

    # Preserve forwarded enquiry content while removing only verbose forward metadata lines
    fwd_match = _FORWARD_HEADER_RE.search(working)
    if fwd_match:
        prefix = working[: fwd_match.start()].strip()
        suffix = working[fwd_match.end() :].strip()
        cleaned_suffix_lines = [
            ln for ln in suffix.splitlines() if not _FORWARD_META_LINE_RE.match(ln.strip())
        ]
        cleaned_suffix = "\n".join(cleaned_suffix_lines).strip()
        working = "\n".join(part for part in (prefix, cleaned_suffix) if part).strip()

    reply_match = _REPLY_SPLIT_RE.search(working)
    if reply_match:
        quoted_parts.append(working[reply_match.start() :].strip())
        working = working[: reply_match.start()].strip()

    # Separate trailing line-by-line `>` quote blocks
    active_lines: list[str] = []
    inline_quotes: list[str] = []
    for line in working.splitlines():
        if line.lstrip().startswith(">"):
            inline_quotes.append(line)
        else:
            active_lines.append(line)
    if inline_quotes:
        quoted_parts.append("\n".join(inline_quotes))
    working = "\n".join(active_lines).strip()

    sig_match = _SIGNATURE_SPLIT_RE.search(working)
    if sig_match:
        quoted_parts.append(working[sig_match.start() :].strip())
        working = working[: sig_match.start()].strip()

    clean_text = working or raw_body.strip()
    quoted_text = "\n\n".join(p for p in quoted_parts if p).strip() or None
    return clean_text, quoted_text


def normalize_email_inbound(
    payload: EmailInboundPayload,
    *,
    settings: Settings,
) -> NormalizedInboundEvent:
    """Convert raw Gmail/email payload into a safe NormalizedInboundEvent."""
    ignore_reason = detect_email_auto_reply_or_loop(
        payload,
        organisation_mailbox=settings.gmail_mailbox_address,
    )
    clean_text, quoted_text = split_quoted_reply_and_signature(payload.body_text)
    if payload.subject.strip() and not payload.subject.lower().startswith(("re:", "fwd:")):
        combined_text = f"{payload.subject.strip()}\n{clean_text}".strip()
    else:
        combined_text = clean_text

    return NormalizedInboundEvent(
        channel="email",
        external_id=payload.from_email.strip().lower(),
        provider_message_id=payload.message_id.strip(),
        thread_reference=(
            payload.gmail_thread_id.strip()
            if payload.gmail_thread_id and payload.gmail_thread_id.strip()
            else None
        ),
        text=combined_text,
        quoted_text=quoted_text,
        file_ids=list(payload.attachment_ids),
        buyer_timezone=payload.buyer_timezone,
        reference_time=payload.reference_time,
        sender_name=payload.from_name.strip() if payload.from_name else None,
        metadata={
            "from_email": payload.from_email.strip().lower(),
            "to_email": payload.to_email.strip().lower() if payload.to_email else None,
            "subject": payload.subject,
            "gmail_thread_id": payload.gmail_thread_id,
            "in_reply_to": payload.in_reply_to,
            "attachment_ids": list(payload.attachment_ids),
        },
        ignore_reason=ignore_reason,
    )
