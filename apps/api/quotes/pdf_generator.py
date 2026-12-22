"""Deterministic versioned PDF quotation draft generator using fpdf2."""

from db.models import Quote
from fpdf import FPDF


def _ascii_safe(value: str) -> str:
    """Sanitize Unicode punctuation so Helvetica core PDF fonts encode deterministically."""
    normalized = value.replace("\u2014", "-").replace("\u2013", "-").replace("\u2192", "->")
    return normalized.encode("latin-1", "replace").decode("latin-1")


def render_quote_pdf(
    *,
    organisation_name: str,
    quote: Quote,
    customer_label: str,
) -> bytes:
    """Render a clean PDF quotation draft for a persisted Quote revision."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", style="B", size=16)
    pdf.cell(
        0,
        10,
        _ascii_safe(f"{organisation_name} - Quotation Draft v{quote.quote_revision}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, f"Quote ID: {quote.id}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        6,
        f"Ticket ID: {quote.ticket_id} (Ticket rev v{quote.ticket_revision})",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        0,
        6,
        _ascii_safe(f"Recipient / Buyer: {customer_label}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        0,
        6,
        _ascii_safe(f"Status: {quote.status.upper()} | Matched SKU: {quote.matched_sku or 'N/A'}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    if quote.stock_checked_at is not None:
        pdf.cell(
            0,
            6,
            f"Stock Checked At (UTC): {quote.stock_checked_at.isoformat()}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.ln(4)

    # Line items header
    pdf.set_font("Helvetica", style="B", size=10)
    pdf.cell(38, 8, "SKU", border=1)
    pdf.cell(18, 8, "Size", border=1)
    pdf.cell(22, 8, "Qty", border=1)
    pdf.cell(32, 8, "Unit Rate", border=1)
    pdf.cell(36, 8, "Line Total", border=1)
    pdf.cell(44, 8, "Rate Version", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", size=9)
    for line in quote.lines:
        pdf.cell(38, 7, line.sku[:18], border=1)
        pdf.cell(18, 7, line.size, border=1)
        pdf.cell(22, 7, str(line.quantity), border=1)
        pdf.cell(32, 7, f"{line.currency} {line.unit_rate:.4f}", border=1)
        pdf.cell(36, 7, f"{line.currency} {line.line_total:.2f}", border=1)
        pdf.cell(44, 7, line.rate_version[:22], border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.cell(
        0,
        7,
        f"Goods Subtotal: {quote.currency} {quote.goods_subtotal:.2f}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", size=10)
    pdf.cell(
        0,
        6,
        f"Approved Discounts: {quote.currency} {quote.discount_total:.2f}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(0, 6, _ascii_safe(f"Freight: {quote.freight_status}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _ascii_safe(f"Tax: {quote.tax_status}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        6,
        _ascii_safe(f"Delivery Commitment: {quote.delivery_status}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    if quote.terms_summary:
        pdf.cell(
            0,
            6,
            _ascii_safe(f"Terms: {quote.terms_summary[:140]}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if quote.approval_snapshot_hash:
        pdf.ln(3)
        pdf.set_font("Helvetica", size=8)
        pdf.cell(
            0,
            5,
            f"Approval Binding Snapshot: {quote.approval_snapshot_hash}",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    return bytes(pdf.output())
