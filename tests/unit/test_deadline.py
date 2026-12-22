"""Unit tests for deterministic deadline parsing."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from apps.api.enquiries.deadline import resolve_deadline


def test_resolve_explicit_iso_and_month_year_dates() -> None:
    ref = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Asia/Dubai"))
    assert resolve_deadline("by 2027-02-20", ref, "Asia/Dubai") == date(2027, 2, 20)
    assert resolve_deadline("before 15 January 2027", ref, "Asia/Dubai") == date(2027, 1, 15)
    assert resolve_deadline("January 28, 2027", ref, "Asia/Dubai") == date(2027, 1, 28)


def test_resolve_month_day_without_year_rolls_forward_past_reference() -> None:
    dec_ref = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Asia/Dubai"))
    assert resolve_deadline("before 15 January", dec_ref, "Asia/Dubai") == date(2027, 1, 15)

    feb_ref = datetime(2027, 2, 1, 10, 0, tzinfo=ZoneInfo("Asia/Dubai"))
    assert resolve_deadline("before 15 January", feb_ref, "Asia/Dubai") == date(2028, 1, 15)


def test_resolve_relative_phrases_and_timezone_boundary() -> None:
    dubai_tue = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Asia/Dubai"))
    assert resolve_deadline("next Friday", dubai_tue, "Asia/Dubai") == date(2027, 1, 1)
    assert resolve_deadline("by Friday", dubai_tue, "Asia/Dubai") == date(2026, 12, 25)
    assert resolve_deadline("in 10 days", dubai_tue, "Asia/Dubai") == date(2027, 1, 1)
    assert resolve_deadline("in 2 weeks", dubai_tue, "Asia/Dubai") == date(2027, 1, 5)
    assert resolve_deadline("end of month", dubai_tue, "Asia/Dubai") == date(2026, 12, 31)

    utc_late = datetime(2026, 12, 31, 22, 0, tzinfo=ZoneInfo("UTC"))
    assert resolve_deadline("tomorrow", utc_late, "UTC") == date(2027, 1, 1)
    assert resolve_deadline("tomorrow", utc_late, "Asia/Dubai") == date(2027, 1, 2)


def test_invalid_timezone_raises_value_error() -> None:
    ref = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("UTC"))
    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        resolve_deadline("tomorrow", ref, "Mars/Olympus")
