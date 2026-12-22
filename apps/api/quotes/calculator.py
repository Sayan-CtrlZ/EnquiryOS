"""Deterministic Decimal quotation calculator."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from apps.api.enquiries.schemas import ExtractedEnquiryFields, ValidationIssue
from apps.api.quotes.catalog import match_variant_rows
from apps.api.quotes.schemas import (
    CatalogProductRow,
    QuoteDraft,
    QuoteExclusions,
    QuoteLine,
    StockShortfall,
)

_CENTS = Decimal("0.01")
_ZERO = Decimal("0.00")

_MODULE_01_SEND_BLOCK_NOTE = (
    "Outbound delivery is disabled in Module 01 prototype; staff review and confirmed "
    "freight/tax/delivery terms are required."
)


def _quantize_money(amount: Decimal) -> Decimal:
    """Round monetary amounts deterministically to 2 decimal places using ROUND_HALF_UP."""
    return amount.quantize(_CENTS, rounding=ROUND_HALF_UP)


def calculate_draft_quote(
    fields: ExtractedEnquiryFields,
    issues: list[ValidationIssue],
    catalog_rows: list[CatalogProductRow],
) -> tuple[QuoteDraft, list[ValidationIssue]]:
    """Compute a deterministic draft quote from validated fields and catalog rows.

    Returns the QuoteDraft plus any catalog/stock/currency issues discovered.
    """
    quote_issues: list[ValidationIssue] = []

    has_size_mismatch = any(issue.code == "SIZE_TOTAL_MISMATCH" for issue in issues)
    if has_size_mismatch:
        return (
            QuoteDraft(
                status="blocked_incomplete",
                can_send=False,
                send_blocked_reason="Size breakdown does not match requested total units.",
                exclusions=QuoteExclusions(),
                notes=["Resolve the quantity mismatch before generating a draft quote."],
            ),
            quote_issues,
        )

    if (
        not fields.product
        or not fields.colour
        or not fields.material
        or fields.gsm is None
        or not fields.quantities_by_size
    ):
        return (
            QuoteDraft(
                status="blocked_incomplete",
                can_send=False,
                send_blocked_reason=(
                    "Required product attributes or size breakdown are incomplete."
                ),
                exclusions=QuoteExclusions(),
                notes=["Complete all product specifications and size quantities to price items."],
            ),
            quote_issues,
        )

    variant_rows = match_variant_rows(
        rows=catalog_rows,
        product=fields.product,
        colour=fields.colour,
        material=fields.material,
        gsm=fields.gsm,
    )
    if not variant_rows:
        quote_issues.append(
            ValidationIssue(
                code="NO_CATALOGUE_MATCH",
                severity="error",
                field_name="product",
                message=(
                    f"No catalog SKU found for {fields.colour} {fields.material} "
                    f"{fields.gsm} GSM {fields.product}."
                ),
            )
        )
        return (
            QuoteDraft(
                status="blocked_no_match",
                can_send=False,
                send_blocked_reason="No matching SKU found in product catalog fixture.",
                exclusions=QuoteExclusions(),
                notes=["Verify SKU, colour, material, and GSM against the approved catalog."],
            ),
            quote_issues,
        )

    rows_by_size = {row.size.upper(): row for row in variant_rows}
    missing_sizes = [
        size for size in fields.quantities_by_size if size.upper() not in rows_by_size
    ]
    if missing_sizes:
        missing_str = ", ".join(missing_sizes)
        quote_issues.append(
            ValidationIssue(
                code="SIZE_NOT_IN_CATALOGUE",
                severity="error",
                field_name="quantities_by_size",
                message=f"Requested size(s) unavailable in catalog for matched SKU: {missing_str}.",
            )
        )
        return (
            QuoteDraft(
                status="blocked_no_match",
                can_send=False,
                send_blocked_reason=f"Size(s) {missing_str} not present in matched SKU catalog.",
                matched_sku=variant_rows[0].sku,
                exclusions=QuoteExclusions(),
            ),
            quote_issues,
        )

    lines: list[QuoteLine] = []
    shortfalls: list[StockShortfall] = []
    currencies: set[str] = set()
    skus: set[str] = set()
    stock_timestamps = [row.stock_checked_at for row in variant_rows]

    for size, requested_qty in fields.quantities_by_size.items():
        row = rows_by_size[size.upper()]
        currencies.add(row.currency)
        skus.add(row.sku)
        shortfall_qty = max(0, requested_qty - row.available_units)
        if shortfall_qty > 0:
            shortfalls.append(
                StockShortfall(
                    sku=row.sku,
                    size=row.size,
                    requested_units=requested_qty,
                    available_units=row.available_units,
                    shortfall_units=shortfall_qty,
                    warehouse=row.warehouse,
                    checked_at=row.stock_checked_at,
                )
            )
            quote_issues.append(
                ValidationIssue(
                    code="STOCK_SHORTFALL",
                    severity="warning",
                    field_name="quantities_by_size",
                    message=(
                        f"Stock shortfall for {row.sku} size {row.size}: requested "
                        f"{requested_qty} units, only {row.available_units} available "
                        f"(short by {shortfall_qty} units)."
                    ),
                )
            )

        line_total = _quantize_money(Decimal(requested_qty) * row.unit_rate)
        lines.append(
            QuoteLine(
                sku=row.sku,
                product_name=row.product_name,
                colour=row.colour,
                material=row.material,
                gsm=row.gsm,
                size=row.size,
                quantity=requested_qty,
                available_units=row.available_units,
                shortfall_units=shortfall_qty,
                unit_rate=_quantize_money(row.unit_rate),
                line_total=line_total,
                currency=row.currency,
                rate_version=row.rate_version,
            )
        )

    if len(currencies) > 1:
        quote_issues.append(
            ValidationIssue(
                code="MIXED_CURRENCY",
                severity="error",
                field_name=None,
                message=f"Matched catalog lines contain mixed currencies: {sorted(currencies)}.",
            )
        )
        return (
            QuoteDraft(
                status="blocked_mixed_currency",
                can_send=False,
                send_blocked_reason="Mixed currencies cannot be summed into a single subtotal.",
                matched_sku=", ".join(sorted(skus)),
                lines=lines,
                goods_subtotal=None,
                currency=None,
                exclusions=QuoteExclusions(),
                stock_checked_at=min(stock_timestamps) if stock_timestamps else None,
                stock_shortfalls=shortfalls,
            ),
            quote_issues,
        )

    goods_subtotal = _quantize_money(sum((line.line_total for line in lines), _ZERO))
    currency = next(iter(currencies))
    matched_sku = ", ".join(sorted(skus))
    latest_stock_ts = min(stock_timestamps) if stock_timestamps else None

    blocking_decision_issues = [
        issue
        for issue in issues
        if issue.severity == "error" or issue.code == "UNTRUSTED_PRICE_INSTRUCTION"
    ]

    status: Literal[
        "ready",
        "blocked_incomplete",
        "blocked_stock_shortfall",
        "blocked_no_match",
        "blocked_mixed_currency",
    ]
    if shortfalls:
        status = "blocked_stock_shortfall"
        send_blocked_reason = (
            "Insufficient stock on one or more sizes; operations review required before sending."
        )
    elif blocking_decision_issues:
        status = "blocked_incomplete"
        send_blocked_reason = blocking_decision_issues[0].message
    else:
        status = "ready"
        send_blocked_reason = _MODULE_01_SEND_BLOCK_NOTE

    notes = [
        "Goods-only subtotal calculated deterministically from catalog CSV rates.",
        "Freight, tax, and delivery dates remain unconfirmed.",
    ]
    if shortfalls:
        notes.append(
            "Stock shortfall detected: do not confirm delivery without split shipment "
            "or production confirmation."
        )

    return (
        QuoteDraft(
            status=status,
            can_send=False,
            send_blocked_reason=send_blocked_reason,
            matched_sku=matched_sku,
            lines=lines,
            goods_subtotal=goods_subtotal,
            currency=currency,
            exclusions=QuoteExclusions(),
            stock_checked_at=latest_stock_ts,
            stock_shortfalls=shortfalls,
            notes=notes,
        ),
        quote_issues,
    )
