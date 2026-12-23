# API Contract — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Reference B (Page 16).*

---

## 1. Conventions

- **Base prefix:** `/v1`
- **Validation:** All request and response schemas are strictly typed via Pydantic v2.
- **Tenant derivation:** `organisation_id` is derived on the server from verified staff membership or scoped channel/session authentication—never trusted blindly from client payloads.
- **Concurrency:** Optimistic locking on mutable resources (`PATCH /v1/tickets/{id}`) using `expected_revision`; stale revisions return `409 Conflict`.
- **Correlation:** Every HTTP request emits and propagates `X-Correlation-ID` across SSE streams, Celery jobs, workflow traces, and audit logs.
- **Streaming:** Real-time processing updates use Server-Sent Events (SSE) with event IDs so clients can reconnect from the last event without resubmitting messages.

---

## 2. Core HTTP Endpoints

### Messages & Intake
- **`POST /v1/messages`**
  - **Input:** `channel`, `external_id`, `thread_reference` (optional), `text`, `file_ids` (optional), `provider_message_id`, `buyer_timezone` (optional).
  - **Behavior:** Verifies membership/channel auth, validates schema, persists message atomically (deduplicating on `(organisation_id, channel, provider_message_id)`), and schedules processing.
  - **Response:** `202 Accepted` returning `{ ticket_id, job_id }`. Duplicate deliveries return the original `{ ticket_id, job_id }` without creating a second ticket or double-counting quantities.

### Tickets & Revisions
- **`GET /v1/tickets/{id}`**
  - **Behavior:** Returns current ticket state, stage, owner, extracted fields, `field_history` evidence spans, active quote summary, and `permitted_actions` for the authenticated role. Returns `404` (without revealing existence) if the ticket belongs to another organisation.
- **`PATCH /v1/tickets/{id}`**
  - **Input:** `expected_revision` plus edited fields, correction reason, stage transition, or merge/unmerge confirmation.
  - **Behavior:** Rejects stale writes with `409 Conflict`, rejects invalid stage transitions with `422` and a clear explanation, records `field_history` diffs, and invalidates affected quote drafts.

### Knowledge & Search
- **`POST /v1/documents`**
  - **Input:** Uploaded file reference (`PDF`, `txt`, `csv`), metadata, effective dates, access scope.
  - **Behavior:** Validates type/size, stores privately, enqueues ingestion/indexing job, and returns `{ document_id, version_id, job_id }`.
- **`GET /v1/jobs/{id}`**
  - **Behavior:** Returns job status (`queued`, `processing`, `ready`, `failed`), progress metadata, and redacted error summary if failed.
- **`POST /v1/search`**
  - **Input:** Query string, optional metadata filters (`document_type`, etc.), top-k.
  - **Behavior:** Executes hybrid retrieval (vector + BM25 + RRF + rerank) filtered strictly by caller's `organisation_id` and active document versions; returns authorized passages with `document_id`, `version_id`, `page_number`/`row_reference`, and excerpt metadata.

### Quotations & Approvals
- **`POST /v1/quotes`**
  - **Input:** `ticket_id`, `ticket_revision`.
  - **Behavior:** Runs server-validated `check_stock`, `get_rate`, and `calculate_quote` (decimal math) to produce a revisioned quote draft. Never accepts unit prices or totals from LLM output.
- **`POST /v1/quotes/{id}/approve`**
  - **Input:** `quote_revision`, `decision` (`approve` | `reject`), `reason`.
  - **Behavior:** Checks `approver` role and active account status; verifies stock/rates are current; binds approval to exact `(quote_revision, recipient, attachments, terms, total)`. Idempotent on repeat clicks.
- **`POST /v1/quotes/{id}/send`**
  - **Input:** `quote_revision`, `channel`, `recipient`, `idempotency_key`.
  - **Behavior:** Re-verifies valid approval, stock, and rate validity; enqueues a single transactional outbox delivery record (`ENABLE_EXTERNAL_SENDS` / simulator controlled).

### Evaluations, Intent Routing & Scalability (Staff / Approver / Admin)
- **`POST /v1/evals`**, **`GET /v1/evals/{id}`**, **`POST /v1/evals/{id}/review`** — Versioned evaluation benchmark runner (`vector`/`bm25`/`hybrid`/`hybrid_rerank`, `direct`/`grounded` modes), deployment safety gate, and mandatory human sign-off.
- **`GET /v1/intent-routing/dataset-info`**, **`POST /v1/intent-routing/experiments`**, **`POST /v1/intent-routing/classify`** — Leak-free 10-class intent evaluation ladder (`TF-IDF`, `Hosted Proxy`, `Compact BERT`, `INT8`, `LoRA`) and strictly `route_only` classifier endpoint.
- **`POST /v1/scalability/runs`**, **`GET /v1/scalability/jobs`**, **`POST /v1/scalability/quota-probe`**, **`GET /metrics`** — Staged `1/10/50` concurrency load suite, per-org RPM/backpressure `429` enforcement, DLQ job locator, and Prometheus metrics exposition.

### Pilot Governance, Safety & Workspace Routes
- **`POST /v1/pilot/kill-switch`**, **`PATCH /v1/pilot/controls`**, **`POST /v1/pilot/revert-trigger`** — Instant halt for external delivery channels and controlled rollout progression (`shadow` → `draft_only` → `limited_approved_sends` → `manual_revert`).
- **`GET /v1/pilot/readiness`**, **`POST /v1/pilot/jobs/{job_id}/recover`**, **`POST /v1/pilot/backup-restore-rehearsal`** — Operational alerts, DLQ failed-job recovery, and isolated staging backup restoration verification.
- **`GET /v1/pilot/quotes/{id}/trace`**, **`POST /v1/pilot/erase`**, **`GET/POST/PATCH /v1/pilot/issues`** — Full quote line/rate/evidence tracer, verifiable deletion across DB/storage/vectors/cache, and named-owner issue register.
- Plus multimodal & daily workspace routes: `/v1/auth/*`, `/v1/channels/*`, `/v1/attachments/*`, `/v1/outbox/*`, `/v1/dashboard/*`, `/v1/catalog/*`, `/v1/customers/*`, `/v1/workflows/*`, and `/v1/admin/*`.

---

## 3. Interactive Enquiry Simulator Routes

Used by the **Enquiry Simulator** UI tab to test live Groq or offline deterministic extraction and quote math against catalog fixtures: `GET /v1/prototype/fixtures`, `POST /v1/prototype/process-enquiry`, and `POST /v1/prototype/recalculate`.
