"""Unit tests for deterministic Decimal quotation calculations."""

from datetime import UTC, date, datetime
from decimal import Decimal

from apps.api.config import PROJECT_ROOT
from apps.api.enquiries.schemas import ExtractedEnquiryFields, ValidationIssue
from apps.api.quotes.calculator import calculate_draft_quote
from apps.api.quotes.catalog import apply_stock_overrides, load_catalog
from apps.api.quotes.schemas import CatalogProductRow


def _complete_fields(**overrides: object) -> ExtractedEnquiryFields:
    data: dict[str, object] = {
        "product": "Cotton T-shirt",
        "colour": "Black",
        "material": "Cotton",
        "gsm": 220,
        "requested_total_units": 500,
        "quantities_by_size": {"M": 200, "L": 300},
        "printing_choice": "plain",
        "destination": "Dubai",
        "deadline_raw": "before 15 January 2027",
        "deadline_date": date(2027, 1, 15),
    }
    data.update(overrides)
    return ExtractedEnquiryFields.model_validate(data)


def test_page1_deterministic_decimal_subtotal() -> None:
    catalog = load_catalog(PROJECT_ROOT / "fixtures" / "products.csv")
    quote, quote_issues = calculate_draft_quote(_complete_fields(), [], catalog)

    assert quote.status == "ready"
    assert quote.can_send is False
    assert quote.matched_sku == "TSH-BLK-220"
    assert quote.goods_subtotal == Decimal("2100.00")
    assert quote.currency == "USD"
    assert len(quote.lines) == 2
    assert quote.lines[0].line_total == Decimal("840.00")
    assert quote.lines[1].line_total == Decimal("1260.00")
    assert "Unconfirmed" in quote.exclusions.freight
    assert "Unconfirmed" in quote.exclusions.tax
    assert "Unconfirmed" in quote.exclusions.delivery
    assert quote.stock_checked_at is not None
    assert quote_issues == []


def test_fractional_decimal_rate_precision() -> None:
    ts = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)
    rows = [
        CatalogProductRow(
            sku="TSH-DEC-200",
            product_name="Cotton T-shirt",
            colour="Black",
            material="Cotton",
            gsm=200,
            size="M",
            available_units=500,
            unit_rate=Decimal("4.335"),
            currency="USD",
            rate_version="RV-TEST",
            stock_checked_at=ts,
            warehouse="DXB-1",
        )
    ]
    fields = _complete_fields(
        gsm=200,
        requested_total_units=3,
        quantities_by_size={"M": 3},
    )
    quote, _ = calculate_draft_quote(fields, [], rows)
    assert quote.goods_subtotal == Decimal("13.01")


def test_stock_shortfall_surfaces_warning_and_blocks_send() -> None:
    catalog = load_catalog(PROJECT_ROOT / "fixtures" / "products.csv")
    overridden = apply_stock_overrides(catalog, {"TSH-BLK-220:L": 280})
    quote, quote_issues = calculate_draft_quote(_complete_fields(), [], overridden)

    assert quote.status == "blocked_stock_shortfall"
    assert quote.can_send is False
    assert quote.goods_subtotal == Decimal("2100.00")
    assert len(quote.stock_shortfalls) == 1
    assert quote.stock_shortfalls[0].size == "L"
    assert quote.stock_shortfalls[0].shortfall_units == 20
    assert [i.code for i in quote_issues] == ["STOCK_SHORTFALL"]


def test_size_mismatch_blocks_quote_calculation() -> None:
    catalog = load_catalog(PROJECT_ROOT / "fixtures" / "products.csv")
    mismatch_issue = ValidationIssue(
        code="SIZE_TOTAL_MISMATCH",
        severity="error",
        field_name="quantities_by_size",
        message="Mismatch",
    )
    fields = _complete_fields(quantities_by_size={"M": 200, "L": 330})
    quote, _ = calculate_draft_quote(fields, [mismatch_issue], catalog)

    assert quote.status == "blocked_incomplete"
    assert quote.goods_subtotal is None
    assert quote.lines == []


def test_mixed_currency_lines_blocked() -> None:
    ts = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)
    rows = [
        CatalogProductRow(
            sku="TSH-MIX-220",
            product_name="Cotton T-shirt",
            colour="Black",
            material="Cotton",
            gsm=220,
            size="M",
            available_units=300,
            unit_rate=Decimal("4.20"),
            currency="USD",
            rate_version="RV-1",
            stock_checked_at=ts,
            warehouse="WH-1",
        ),
        CatalogProductRow(
            sku="TSH-MIX-220",
            product_name="Cotton T-shirt",
            colour="Black",
            material="Cotton",
            gsm=220,
            size="L",
            available_units=300,
            unit_rate=Decimal("15.40"),
            currency="AED",
            rate_version="RV-1",
            stock_checked_at=ts,
            warehouse="WH-1",
        ),
    ]
    quote, quote_issues = calculate_draft_quote(_complete_fields(), [], rows)

    assert quote.status == "blocked_mixed_currency"
    assert quote.goods_subtotal is None
    assert [i.code for i in quote_issues] == ["MIXED_CURRENCY"]


def test_product_matching_handles_adjective_prefixed_llm_product_names() -> None:
    catalog = load_catalog(PROJECT_ROOT / "fixtures" / "products.csv")
    fields = _complete_fields(product="black cotton T-shirts")
    quote, quote_issues = calculate_draft_quote(fields, [], catalog)

    assert quote.status == "ready"
    assert quote.matched_sku == "TSH-BLK-220"
    assert quote.goods_subtotal == Decimal("2100.00")
    assert quote_issues == []
