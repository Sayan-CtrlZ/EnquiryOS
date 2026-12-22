# Module 04 — Answer from Company Documents

*Status: Completed (Verified on Supabase pgvector 0.8.2 + Chrome E2E) | Prerequisite: Module 03 | Target Schedule: Week 3*
*Reference: `EnquiryOS_PRD.pdf`, Page 6.*

---

## Goal

Enable businesses to upload policies, FAQs, shipping rules, and catalogues, retrieve exact passages using hybrid search, and generate grounded answers with clickable citations—while keeping live stock and rates strictly in structured tables.

---

## Core Requirements

1. **Ingestion Pipeline (`POST /v1/documents`, `GET /v1/jobs/{id}`):**
   - Accept `PDF`, `txt`, and `csv`; check content type/size, scan files, store privately in S3-compatible storage, and expose job state (`queued`, `processing`, `ready`, `failed`).
   - Use **OCR** on scanned pages and flag uncertain text.
   - Parse structure with **Docling**, preserving headings, page numbers, and table headers attached to rows.
   - Start with `400`-token prose chunks with `50`-token overlap; support comparison with section-based splits.
2. **Versioned Incremental Indexing:**
   - Store `section_id`, `source_version`, `access_scope`, `effective_dates`, `content_hash`, `embedding_model`, and `embedding_dim`.
   - Embed with multilingual **BGE** into `pgvector`.
   - On update, diff by stable `section_id` and `content_hash` to re-embed **only** changed passages and affected neighbors, retire deleted chunks, switch active version atomically, and invalidate stale cached answers.
3. **Hybrid Retrieval & Verification (`POST /v1/search`):**
   - Run dense vector search + exact-term BM25 search, both filtered by `organisation_id` and active version.
   - Fuse via **Reciprocal Rank Fusion (RRF)** and rerank top candidates with a BGE reranker.
   - Require document, page, or row citations with click-to-view excerpt; route missing, conflicting, or expired evidence to `"needs review"`.
   - Fence document content as untrusted data.

---

## Acceptance Test

1. Ask whether orders under `100` pieces qualify for international shipping → retrieve correct policy citation.
2. Update **only** that shipping policy section and re-index → confirm citation updates to the new version, old policy text disappears from results, and unrelated sections retain their existing embeddings untouched.
3. Remove the rule completely → confirm the response explicitly flags `"needs review"` instead of guessing.
