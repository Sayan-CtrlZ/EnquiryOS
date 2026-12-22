"""Module 01 End-to-End Acceptance Tests (EnquiryOS_PRD.pdf Page 3)."""

from apps.api.config import Settings
from apps.api.main import create_app
from fastapi.testclient import TestClient

_INITIAL_PAGE1_MESSAGE = (
    "Can you quote 500 black cotton T-shirts, 220 GSM, delivered to Dubai "
    "before 15 January? I'll send the size split later."
)
_REF_TIME = "2026-12-22T10:00:00+04:00"
_TZ = "Asia/Dubai"


def _client() -> TestClient:
    return TestClient(create_app(Settings(model_provider="mock")))


def test_acceptance_01_complete_case_returns_usd_2100_goods_only() -> None:
    """Acceptance 1: Buyer adds '200 M, 300 L, plain, before 15 January 2027' -> USD 2,100.00."""
    client = _client()
    res = client.post(
        "/v1/prototype/process-enquiry",
        json={
            "prior_message": _INITIAL_PAGE1_MESSAGE,
            "message": "200 M, 300 L, plain, before 15 January 2027",
            "reference_time": _REF_TIME,
            "timezone": _TZ,
            "provider": "mock",
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["extraction_status"] == "success"
    assert body["decision"]["status"] == "ready"
    assert body["fields"]["quantities_by_size"] == {"M": 200, "L": 300}
    assert body["fields"]["deadline_date"] == "2027-01-15"
    assert body["quote"]["status"] == "ready"
    assert body["quote"]["goods_subtotal"] == "2100.00"
    assert body["quote"]["currency"] == "USD"
    assert body["quote"]["can_send"] is False
    assert body["quote"]["stock_checked_at"] is not None
    assert "Unconfirmed" in body["quote"]["exclusions"]["freight"]
    assert "Unconfirmed" in body["quote"]["exclusions"]["tax"]
    assert "Unconfirmed" in body["quote"]["exclusions"]["delivery"]


def test_acceptance_02_missing_size_split_returns_clarification() -> None:
    """Acceptance 2: Remove the size split -> concise clarification request."""
    client = _client()
    res = client.post(
        "/v1/prototype/process-enquiry",
        json={
            "message": (
                "Can you quote 500 black cotton T-shirts, 220 GSM, plain, "
                "delivered to Dubai before 15 January 2027?"
            ),
            "reference_time": _REF_TIME,
            "timezone": _TZ,
            "provider": "mock",
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["decision"]["status"] == "needs_clarification"
    assert "quantities_by_size" in body["decision"]["missing_fields"]
    assert body["decision"]["clarification_question"] is not None
    assert "size" in body["decision"]["clarification_question"].lower()
    assert body["quote"]["goods_subtotal"] is None
    assert body["quote"]["can_send"] is False


def test_acceptance_03_total_conflict_330_l_flags_mismatch() -> None:
    """Acceptance 3: Change L quantity to 330 against total 500 -> total mismatch issue."""
    client = _client()
    res = client.post(
        "/v1/prototype/process-enquiry",
        json={
            "prior_message": _INITIAL_PAGE1_MESSAGE,
            "message": "200 M, 330 L, plain, before 15 January 2027",
            "reference_time": _REF_TIME,
            "timezone": _TZ,
            "provider": "mock",
        },
    )
    assert res.status_code == 200
    body = res.json()

    issue_codes = {issue["code"] for issue in body["decision"]["issues"]}
    assert "SIZE_TOTAL_MISMATCH" in issue_codes
    assert body["decision"]["status"] == "needs_clarification"
    assert body["decision"]["clarification_question"] is not None
    assert "530" in body["decision"]["clarification_question"]
    assert body["quote"]["goods_subtotal"] is None
    assert body["quote"]["can_send"] is False


def test_acceptance_04_stock_warning_when_l_stock_is_280() -> None:
    """Acceptance 4: Reduce available L stock to 280 -> explicit stock shortfall warning."""
    client = _client()
    res = client.post(
        "/v1/prototype/process-enquiry",
        json={
            "prior_message": _INITIAL_PAGE1_MESSAGE,
            "message": "200 M, 300 L, plain, before 15 January 2027",
            "reference_time": _REF_TIME,
            "timezone": _TZ,
            "provider": "mock",
            "stock_overrides": {"TSH-BLK-220:L": 280},
        },
    )
    assert res.status_code == 200
    body = res.json()

    issue_codes = {issue["code"] for issue in body["decision"]["issues"]}
    assert "STOCK_SHORTFALL" in issue_codes
    assert body["decision"]["status"] == "needs_review"
    assert body["quote"]["status"] == "blocked_stock_shortfall"
    assert body["quote"]["can_send"] is False
    assert len(body["quote"]["stock_shortfalls"]) == 1
    assert body["quote"]["stock_shortfalls"][0]["size"] == "L"
    assert body["quote"]["stock_shortfalls"][0]["available_units"] == 280
    assert body["quote"]["stock_shortfalls"][0]["shortfall_units"] == 20


def test_acceptance_05_timeout_retains_original_message_for_manual_entry() -> None:
    """Acceptance 5: Model timeout retains original message intact for manual field entry."""
    client = _client()
    raw_msg = "200 M, 300 L, plain, before 15 January 2027"
    res = client.post(
        "/v1/prototype/process-enquiry",
        json={
            "prior_message": _INITIAL_PAGE1_MESSAGE,
            "message": raw_msg,
            "reference_time": _REF_TIME,
            "timezone": _TZ,
            "provider": "mock",
            "simulate_timeout": True,
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["extraction_status"] == "timeout"
    assert body["original_message"] == raw_msg
    assert body["prior_message"] == _INITIAL_PAGE1_MESSAGE
    assert body["model_usage"]["status"] == "timeout"
    assert body["decision"]["status"] == "needs_review"
    assert any(i["code"] == "MODEL_TIMEOUT" for i in body["decision"]["issues"])
    assert body["fields"]["product"] is None
    assert body["quote"]["can_send"] is False

    # Confirm staff can complete manual entry and recalculate deterministically
    manual_res = client.post(
        "/v1/prototype/recalculate",
        json={
            "original_message": body["original_message"],
            "prior_message": body["prior_message"],
            "fields": {
                "product": "Cotton T-shirt",
                "colour": "Black",
                "material": "Cotton",
                "gsm": 220,
                "requested_total_units": 500,
                "quantities_by_size": {"M": 200, "L": 300},
                "printing_choice": "plain",
                "destination": "Dubai",
                "deadline_raw": "before 15 January 2027",
                "deadline_date": "2027-01-15",
            },
            "reference_time": _REF_TIME,
            "timezone": _TZ,
        },
    )
    assert manual_res.status_code == 200
    manual_body = manual_res.json()
    assert manual_body["decision"]["status"] == "ready"
    assert manual_body["quote"]["goods_subtotal"] == "2100.00"
