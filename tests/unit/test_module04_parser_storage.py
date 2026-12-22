"""Unit tests for Module 04 upload scanning, Docling/structured parsing & chunking."""

import io

import pytest
from apps.api.enquiries.errors import DomainValidationError
from apps.api.knowledge.parser import parse_and_chunk_document
from apps.api.knowledge.storage import validate_and_scan_upload
from pypdf import PdfWriter


def test_upload_scanner_allows_valid_and_blocks_unsafe_files() -> None:
    name, ext, _, digest = validate_and_scan_upload(
        filename="../../evil_path/shipping_policy.txt",
        content_type="text/plain",
        raw_bytes=b"Orders under 100 pieces ship via courier.",
        max_bytes=1024 * 1024,
    )
    assert name == "shipping_policy.txt"
    assert ext == ".txt"
    assert len(digest) == 64

    with pytest.raises(DomainValidationError):
        validate_and_scan_upload(
            filename="malware.exe",
            content_type="application/octet-stream",
            raw_bytes=b"MZ\x90\x00",
            max_bytes=1024 * 1024,
        )

    with pytest.raises(DomainValidationError):
        validate_and_scan_upload(
            filename="xss.txt",
            content_type="text/plain",
            raw_bytes=b"<script>alert(1)</script>",
            max_bytes=1024 * 1024,
        )

    with pytest.raises(DomainValidationError):
        validate_and_scan_upload(
            filename="fake.pdf",
            content_type="application/pdf",
            raw_bytes=b"not really a pdf",
            max_bytes=1024 * 1024,
        )


def test_csv_parser_preserves_headers_with_every_row() -> None:
    csv_bytes = (
        b"rule_id,destination,min_units,shipping_mode\n"
        b"R1,International,1,Air Express Courier (<100 pcs)\n"
        b"R2,UAE Domestic,50,Van Delivery\n"
    )
    _, chunks = parse_and_chunk_document(
        raw_bytes=csv_bytes,
        extension=".csv",
        filename="shipping_rules.csv",
        chunk_strategy="section",
    )
    assert len(chunks) == 2
    assert chunks[0].row_reference == "Row 2"
    assert "shipping_mode: Air Express Courier" in chunks[0].content
    assert "destination: International" in chunks[0].content
    assert chunks[1].row_reference == "Row 3"


def test_prose_400_token_overlap_and_section_isolated_neighbors() -> None:
    sec_a_words = [f"alpha{i}" for i in range(460)]
    sec_b_words = [f"beta{i}" for i in range(30)]
    doc_txt = (
        "# Shipping Rules\n"
        + " ".join(sec_a_words)
        + "\n\n# Payment Terms\n"
        + " ".join(sec_b_words)
    )
    _, chunks = parse_and_chunk_document(
        raw_bytes=doc_txt.encode("utf-8"),
        extension=".txt",
        chunk_strategy="fixed_400",
    )
    assert len(chunks) == 3
    # Same-section chunks share 50-token overlap & neighbor hash pointers
    assert chunks[0].section_id.startswith("sec-shipping-rules#p0")
    assert chunks[1].section_id.startswith("sec-shipping-rules#p1")
    assert chunks[0].next_chunk_hash == chunks[1].content_hash
    assert chunks[1].prev_chunk_hash == chunks[0].content_hash
    # Unrelated section keeps isolated prev/next hashes so shipping edits don't invalidate it
    assert chunks[2].section_id == "sec-payment-terms"
    assert chunks[2].prev_chunk_hash is None
    assert chunks[1].next_chunk_hash is None


def test_blank_scanned_pdf_flags_ocr_uncertainty() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    _, chunks = parse_and_chunk_document(
        raw_bytes=buf.getvalue(),
        extension=".pdf",
        filename="scan.pdf",
        chunk_strategy="section",
    )
    assert len(chunks) == 1
    assert chunks[0].page_number == 1
    assert chunks[0].ocr_uncertain is True
