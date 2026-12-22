"""Deterministic relative and explicit deadline parsing."""

import calendar
import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_WEEKDAYS: dict[str, int] = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DMY_MONTH_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)(?:,?\s+(\d{4}))?\b")
_MONTH_DY_RE = re.compile(r"\b([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b")
_IN_DELTA_RE = re.compile(r"\bin\s+(\d+)\s+(day|days|week|weeks)\b")
_NEXT_WEEKDAY_RE = re.compile(r"\bnext\s+([A-Za-z]+)\b")
_THIS_WEEKDAY_RE = re.compile(r"\b(?:this|by|before|on)\s+([A-Za-z]+)\b")
_END_OF_MONTH_RE = re.compile(r"\bend\s+of\s+(?:the\s+)?(month|[A-Za-z]+)\b")


def get_zoneinfo(timezone_name: str) -> ZoneInfo:
    """Validate and return a ZoneInfo object, raising ValueError on invalid names."""
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown IANA timezone: {timezone_name}") from exc


def to_local_date(reference_time: datetime, timezone_name: str) -> date:
    """Convert an aware (or UTC-assumed naive) datetime into the buyer's local calendar date."""
    tz = get_zoneinfo(timezone_name)
    aware_time = (
        reference_time
        if reference_time.tzinfo is not None
        else reference_time.replace(tzinfo=UTC)
    )
    return aware_time.astimezone(tz).date()


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _next_occurrence_for_month_day(ref_date: date, month: int, day: int) -> date | None:
    candidate = _safe_date(ref_date.year, month, day)
    if candidate is None:
        return None
    if candidate < ref_date:
        return _safe_date(ref_date.year + 1, month, day)
    return candidate


def resolve_deadline(
    raw_deadline: str | None,
    reference_time: datetime,
    timezone_name: str,
) -> date | None:
    """Resolve an explicit or relative deadline phrase deterministically.

    Relative dates (such as ``before 15 January`` or ``next Friday``) are evaluated
    against ``reference_time`` converted to ``timezone_name``.
    """
    if not raw_deadline or not raw_deadline.strip():
        return None

    ref_date = to_local_date(reference_time, timezone_name)
    text = " ".join(raw_deadline.strip().lower().split())

    iso_match = _ISO_DATE_RE.search(text)
    if iso_match:
        return _safe_date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))

    dmy_match = _DMY_MONTH_RE.search(text)
    if dmy_match and dmy_match.group(2) in _MONTHS:
        day = int(dmy_match.group(1))
        month = _MONTHS[dmy_match.group(2)]
        year_str = dmy_match.group(3)
        if year_str:
            return _safe_date(int(year_str), month, day)
        return _next_occurrence_for_month_day(ref_date, month, day)

    mdy_match = _MONTH_DY_RE.search(text)
    if mdy_match and mdy_match.group(1) in _MONTHS:
        month = _MONTHS[mdy_match.group(1)]
        day = int(mdy_match.group(2))
        year_str = mdy_match.group(3)
        if year_str:
            return _safe_date(int(year_str), month, day)
        return _next_occurrence_for_month_day(ref_date, month, day)

    if "today" in text:
        return ref_date
    if "tomorrow" in text:
        return ref_date + timedelta(days=1)

    in_match = _IN_DELTA_RE.search(text)
    if in_match:
        amount = int(in_match.group(1))
        unit = in_match.group(2)
        days = amount * 7 if unit.startswith("week") else amount
        return ref_date + timedelta(days=days)

    next_wd_match = _NEXT_WEEKDAY_RE.search(text)
    if next_wd_match and next_wd_match.group(1) in _WEEKDAYS:
        target_wd = _WEEKDAYS[next_wd_match.group(1)]
        days_until_next_monday = 7 - ref_date.weekday()
        next_monday = ref_date + timedelta(days=days_until_next_monday)
        return next_monday + timedelta(days=target_wd)

    this_wd_match = _THIS_WEEKDAY_RE.search(text)
    if this_wd_match and this_wd_match.group(1) in _WEEKDAYS:
        target_wd = _WEEKDAYS[this_wd_match.group(1)]
        delta = (target_wd - ref_date.weekday()) % 7
        return ref_date + timedelta(days=delta)

    eom_match = _END_OF_MONTH_RE.search(text)
    if eom_match:
        target = eom_match.group(1)
        if target == "month":
            last_day = calendar.monthrange(ref_date.year, ref_date.month)[1]
            return date(ref_date.year, ref_date.month, last_day)
        if target in _MONTHS:
            month = _MONTHS[target]
            year = ref_date.year if month >= ref_date.month else ref_date.year + 1
            last_day = calendar.monthrange(year, month)[1]
            candidate = date(year, month, last_day)
            if candidate < ref_date:
                year += 1
                last_day = calendar.monthrange(year, month)[1]
                candidate = date(year, month, last_day)
            return candidate

    return None
