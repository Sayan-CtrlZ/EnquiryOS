"""Structure-aware parser & chunker for PDF, TXT/Markdown, and CSV (with Docling option)."""

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from typing import Literal

from pypdf import PdfReader

ChunkStrategy = Literal["fixed_400", "section"]

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)[.)]\s+([A-Z][^\n]{2,80})\s*$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_OCR_UNCERTAIN_MARKER_RE = re.compile(r"\[OCR_UNCERTAIN\]", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ParsedChunk:
    """Single parsed and hashed passage ready for incremental pgvector/BM25 indexing."""

    chunk_index: int
    section_id: str
    section_title: str | None
    page_number: int | None
    row_reference: str | None
    chunk_strategy: ChunkStrategy
    token_count: int
    content: str
    content_hash: str
    prev_chunk_hash: str | None
    next_chunk_hash: str | None
    ocr_uncertain: bool


def _slugify_section(title: str) -> str:
    slug = _SLUG_RE.sub("-", title.strip().lower()).strip("-")
    return slug[:120] or "general"


def _tokenize_words(text: str) -> list[str]:
    return text.split()


def _window_tokens(
    tokens: list[str],
    *,
    chunk_size: int = 400,
    overlap: int = 50,
) -> list[list[str]]:
    if len(tokens) <= chunk_size:
        return [tokens] if tokens else []
    windows: list[list[str]] = []
    step = max(1, chunk_size - overlap)
    idx = 0
    while idx < len(tokens):
        window = tokens[idx : idx + chunk_size]
        if window:
            windows.append(window)
        if idx + chunk_size >= len(tokens):
            break
        idx += step
    return windows


def _parse_text_sections(
    text: str,
    *,
    page_number: int | None = None,
    base_ocr_uncertain: bool = False,
) -> list[tuple[str, str | None, int | None, str | None, str, bool]]:
    """Split text into structured heading sections."""
    lines = text.splitlines()
    sections: list[tuple[str, str | None, int | None, str | None, list[str], bool]] = []
    current_title: str | None = None
    current_id = "sec-general"
    current_lines: list[str] = []
    current_ocr = base_ocr_uncertain

    def flush_section() -> None:
        nonlocal current_lines, current_ocr
        joined = "\n".join(line.strip() for line in current_lines if line.strip()).strip()
        if joined:
            has_marker = current_ocr or bool(_OCR_UNCERTAIN_MARKER_RE.search(joined))
            sections.append(
                (current_id, current_title, page_number, None, [joined], has_marker)
            )
        current_lines = []
        current_ocr = base_ocr_uncertain

    for raw_line in lines:
        stripped = raw_line.strip()
        m_hash = _HEADING_RE.match(stripped)
        m_num = _NUMBERED_HEADING_RE.match(stripped) if not m_hash else None

        if m_hash:
            flush_section()
            current_title = m_hash.group(2).strip()
            current_id = f"sec-{_slugify_section(current_title)}"
            current_lines.append(current_title)
            continue
        if m_num:
            flush_section()
            current_title = m_num.group(2).strip()
            current_id = f"sec-{_slugify_section(current_title)}"
            current_lines.append(stripped)
            continue
        if (
            len(stripped) >= 4
            and len(stripped) <= 72
            and stripped.endswith(":")
            and not stripped.startswith("-")
        ):
            flush_section()
            current_title = stripped[:-1].strip()
            current_id = f"sec-{_slugify_section(current_title)}"
            current_lines.append(stripped)
            continue

        if _OCR_UNCERTAIN_MARKER_RE.search(stripped):
            current_ocr = True
        current_lines.append(raw_line)

    flush_section()
    return [
        (sec_id, title, pg, row_ref, body[0], ocr_flag)
        for sec_id, title, pg, row_ref, body, ocr_flag in sections
    ]


def _parse_csv_rows(
    text: str,
) -> list[tuple[str, str | None, int | None, str | None, str, bool]]:
    """Parse CSV while preserving headers attached to every data row."""
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        return []
    headers = [h.strip() for h in reader[0]]
    blocks: list[tuple[str, str | None, int | None, str | None, str, bool]] = []
    for row_idx, row in enumerate(reader[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        pairs: list[str] = []
        for col_idx, val in enumerate(row):
            header = (
                headers[col_idx]
                if col_idx < len(headers) and headers[col_idx]
                else f"col_{col_idx + 1}"
            )
            cleaned_val = val.strip()
            if cleaned_val:
                pairs.append(f"{header}: {cleaned_val}")
        row_text = "; ".join(pairs)
        sec_key = row[0].strip() if row and row[0].strip() else f"row-{row_idx}"
        sec_id = f"csv-{_slugify_section(sec_key)}"
        blocks.append(
            (sec_id, f"CSV Row {row_idx}", None, f"Row {row_idx}", row_text, False)
        )
    return blocks


def _try_docling_extract(raw_bytes: bytes, filename: str) -> str | None:
    """Optional Docling document parser when rag-local extra is installed."""
    try:
        from docling.document_converter import DocumentConverter  # type: ignore[import-not-found]
    except Exception:
        return None
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_file = Path(tmpdir) / filename
        tmp_file.write_bytes(raw_bytes)
        converter = DocumentConverter()
        res = converter.convert(str(tmp_file))
        md = res.document.export_to_markdown()
        return str(md) if md else None


def parse_and_chunk_document(
    *,
    raw_bytes: bytes,
    extension: str,
    filename: str = "document.txt",
    chunk_strategy: ChunkStrategy = "fixed_400",
    prefer_docling: bool = False,
) -> tuple[str, list[ParsedChunk]]:
    """Parse PDF/TXT/CSV into structured sections and hashed token chunks."""
    parser_used = "structured"
    raw_blocks: list[tuple[str, str | None, int | None, str | None, str, bool]] = []

    if prefer_docling and extension == ".pdf":
        docling_md = _try_docling_extract(raw_bytes, filename)
        if docling_md:
            parser_used = "docling"
            raw_blocks = _parse_text_sections(docling_md, page_number=1)

    if not raw_blocks:
        if extension == ".csv":
            decoded = raw_bytes.decode("utf-8")
            raw_blocks = _parse_csv_rows(decoded)
        elif extension == ".pdf":
            reader = PdfReader(io.BytesIO(raw_bytes))
            for page_idx, page in enumerate(reader.pages, start=1):
                extracted = (page.extract_text() or "").strip()
                if len(extracted) < 15:
                    # Scanned page with little/no embedded text layer; mark OCR uncertainty
                    fallback_txt = extracted or f"Scanned PDF page {page_idx} requires OCR review."
                    raw_blocks.extend(
                        _parse_text_sections(
                            fallback_txt,
                            page_number=page_idx,
                            base_ocr_uncertain=True,
                        )
                    )
                else:
                    raw_blocks.extend(_parse_text_sections(extracted, page_number=page_idx))
        else:
            decoded = raw_bytes.decode("utf-8")
            raw_blocks = _parse_text_sections(decoded, page_number=1)

    chunks_tmp: list[tuple[str, str | None, int | None, str | None, int, str, bool]] = []
    seen_section_ids: dict[str, int] = {}

    for sec_id, sec_title, page_num, row_ref, content, ocr_flag in raw_blocks:
        occ = seen_section_ids.get(sec_id, 0) + 1
        seen_section_ids[sec_id] = occ
        unique_sec_id = sec_id if occ == 1 else f"{sec_id}-{occ}"

        if chunk_strategy == "section":
            tokens = _tokenize_words(content)
            if tokens:
                chunks_tmp.append(
                    (unique_sec_id, sec_title, page_num, row_ref, len(tokens), content, ocr_flag)
                )
        else:
            tokens = _tokenize_words(content)
            windows = _window_tokens(tokens, chunk_size=400, overlap=50)
            for w_idx, w_tokens in enumerate(windows):
                chunk_sec_id = unique_sec_id if len(windows) == 1 else f"{unique_sec_id}#p{w_idx}"
                chunk_txt = " ".join(w_tokens)
                chunks_tmp.append(
                    (
                        chunk_sec_id,
                        sec_title,
                        page_num,
                        row_ref,
                        len(w_tokens),
                        chunk_txt,
                        ocr_flag,
                    )
                )

    hashes = [hashlib.sha256(item[5].encode("utf-8")).hexdigest() for item in chunks_tmp]
    base_sections = [item[0].split("#p")[0] for item in chunks_tmp]
    final_chunks: list[ParsedChunk] = []
    for idx, (
        sec_id,
        sec_title,
        page_num,
        row_ref,
        tok_cnt,
        txt,
        ocr_flag,
    ) in enumerate(chunks_tmp):
        prev_hash = (
            hashes[idx - 1]
            if idx > 0 and base_sections[idx - 1] == base_sections[idx]
            else None
        )
        next_hash = (
            hashes[idx + 1]
            if idx + 1 < len(hashes) and base_sections[idx + 1] == base_sections[idx]
            else None
        )
        final_chunks.append(
            ParsedChunk(
                chunk_index=idx,
                section_id=sec_id,
                section_title=sec_title,
                page_number=page_num,
                row_reference=row_ref,
                chunk_strategy=chunk_strategy,
                token_count=tok_cnt,
                content=txt,
                content_hash=hashes[idx],
                prev_chunk_hash=prev_hash,
                next_chunk_hash=next_hash,
                ocr_uncertain=ocr_flag,
            )
        )

    return parser_used, final_chunks
