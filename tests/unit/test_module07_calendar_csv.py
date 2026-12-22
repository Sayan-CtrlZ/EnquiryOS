"""Unit tests for Module 07 business-calendar reminders, opt-outs & CSV preview."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from apps.api.enquiries.errors import DomainValidationError
from apps.api.workspace.catalog_import import parse_and_validate_catalog_csv
from apps.api.workspace.reminders import compute_business_due_at, detect_reminder_opt_out


def test_compute_business_due_at_skips_weekends_in_org_timezone() -> None:
    # Thursday 2026-12-24 14:00+04:00 (Dubai). With Mon-Fri working days:
    # +1 business day = Fri Dec 25, +2 business days = Mon Dec 28 (skips Sat Dec 26 & Sun Dec 27)
    thu_utc = datetime(2026, 12, 24, 14, 0, tzinfo=ZoneInfo("Asia/Dubai")).astimezone(UTC)
    due = compute_business_due_at(
        thu_utc,
        business_days=2,
        timezone_name="Asia/Dubai",
        working_days=[0, 1, 2, 3, 4],
    )
    due_local = due.astimezone(ZoneInfo("Asia/Dubai"))
    assert due_local.date().isoformat() == "2026-12-28"
    assert due_local.hour == 14

    # UAE Sun-Thu working calendar ([6,0,1,2,3]): skips Fri Dec 25 & Sat Dec 26
    due_sun_thu = compute_business_due_at(
        thu_utc,
        business_days=2,
        timezone_name="Asia/Dubai",
        working_days=[6, 0, 1, 2, 3],
    )
    assert due_sun_thu.astimezone(ZoneInfo("Asia/Dubai")).date().isoformat() == "2026-12-28"


def test_detect_reminder_opt_out_phrases() -> None:
    assert detect_reminder_opt_out("Please opt out of reminders, thank you.") is True
    assert detect_reminder_opt_out("Unsubscribe me from follow-up emails") is True
    assert detect_reminder_opt_out("Stop follow ups please") is True
    assert detect_reminder_opt_out("Can we confirm stock for 500 black shirts?") is False


def test_csv_preview_validates_types_and_bounds() -> None:
    valid_csv = (
        "sku,product_name,colour,material,gsm,size,available_units,unit_rate,currency,"
        "rate_version,min_qty,max_qty,warehouse\n"
        "TSH-BLK-220,Cotton T-shirt,Black,Cotton,220,M,600,4.25,USD,v2,1,999,DXB\n"
    )
    ok = parse_and_validate_catalog_csv(valid_csv)
    assert ok.can_commit is True
    assert ok.valid_count == 1
    assert ok.error_count == 0

    bad_csv = (
        "sku,product_name,colour,material,gsm,size,available_units,unit_rate,currency,"
        "rate_version,min_qty,max_qty\n"
        "TSH-BLK-220,Cotton T-shirt,Black,Cotton,-5,M,-1,abc,USD,v2,10,5\n"
    )
    bad = parse_and_validate_catalog_csv(bad_csv)
    assert bad.can_commit is False
    assert bad.error_count == 1
    assert len(bad.rows[0].errors) >= 4

    with pytest.raises(DomainValidationError):
        parse_and_validate_catalog_csv("sku,size\nTSH,M\n")
