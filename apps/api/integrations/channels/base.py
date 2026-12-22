"""Normalized channel event contract mapping every channel into TicketService."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class NormalizedInboundEvent:
    """Common channel envelope passed into unified enquiry intake."""

    channel: str
    external_id: str
    provider_message_id: str
    text: str
    thread_reference: str | None = None
    quoted_text: str | None = None
    file_ids: list[str] = field(default_factory=list)
    buyer_timezone: str | None = None
    reference_time: datetime | None = None
    sender_name: str | None = None
    sender_phone: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    ignore_reason: str | None = None
