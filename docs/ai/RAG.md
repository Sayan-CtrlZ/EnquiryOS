# Hybrid RAG & Incremental Indexing — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 04 (Page 6) & Reference B (Page 16).*

---

## 1. Scope & Grounding Boundary

Company policies, FAQs, shipping rules, technical specifications, and catalogue descriptions live in the RAG knowledge base. **Live stock counts and exact unit rates never come from RAG text**—they always come from structured tables (`inventory_snapshots`, `rate_versions`).

---

## 2. Document Ingestion Pipeline

1. **Validate & Store:**
   - Accept `PDF`, `txt`, and `csv` initially; verify MIME type and byte limits; scan files; store original privately in S3-compatible storage; track job state (`queued`, `processing`, `ready`, `failed`).
   - Run OCR on scanned PDF pages and flag uncertain text segments for staff awareness.
2. **Parse & Split:**
   - Use **Docling** to preserve document structure (headings, page numbers, table headers repeated/attached to table rows).
   - Start with **400-token passages with 50-token overlap** for prose; run controlled comparisons against **section-based splits** in Module 09.
3. **Index & Version:**
   - Persist `document_id`, `version_id`, `organisation_id`, `section_id`, `access_scope`, `effective_from`, `effective_to`, `page_number`/`row_reference`, `content_hash`, `embedding_model`, and `embedding_dim`.
   - Embed with multilingual **BGE** embeddings into **pgvector**.
4. **Incremental Updates (Avoid Full Re-Embedding):**
   - Match stable `section_id`s between the previous and new versions and compare `content_hash` values.
   - Regenerate embeddings **only** for changed sections and affected neighbors; retire deleted sections.
   - Atomically flip `is_active` to the new validated version and invalidate stale cached answers.

---

## 3. Retrieval, Reranking & Verification

1. **Tenant & Version Pre-Filter:** Filter both vector and keyword queries strictly by `organisation_id`, `is_active = true`, and valid effective dates before scoring/merging.
2. **Hybrid Search:** Combine dense vector similarity (`pgvector`) with exact-term BM25 keyword search (essential for SKU codes, GSM numbers, and product codes) via **Reciprocal Rank Fusion (RRF)**. Start with PostgreSQL full-text/BM25; add OpenSearch comparison once basic retrieval tests pass.
3. **Cross-Encoder Reranking:** Rerank top fused candidates with a BGE reranker and pass a small, numbered evidence set to generation.
4. **Citation & Conflict Handling:**
   - Require document, page, or row references for every material claim; UI highlights the excerpt on click.
   - Missing evidence, conflicting rules, or expired policies route explicitly to `"needs review"` rather than guessing.
   - Treat all document text as untrusted data (prompt injection defense).
