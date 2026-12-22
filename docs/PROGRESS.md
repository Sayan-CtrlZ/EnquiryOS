# Project Progress Tracker

*Last updated: 2026-12-22*
*Current phase: Module 07 completed and verified end-to-end against Supabase PostgreSQL (`0006_module07_workspace`), `Overview` dashboard counts/filters, `Inbox & Customers` undo-merge + business-calendar follow-up reminders with auto-cancel on buyer reply/opt-out/close, `Enquiry Pipeline` table & stages, `Products & Quotes` CSV preview/import & side-by-side diff, `Knowledge & Settings`, keyboard nav & `375px` mobile responsive Chrome UI (`http://127.0.0.1:5173`). Ready to begin Module 08.*

---

## Module Status

| Module | Name | Status | Spec | Acceptance Tests | Notes |
|---|---|---|---|---|---|
| **01** | From message to draft quote | **Completed** | [01-enquiry-processing.md](modules/01-enquiry-processing.md) | **Passed (27/27 pytest + live Chrome/Groq E2E)** | Implemented `apps/api`, `apps/web` (`shadcn/ui`), `fixtures/` (`products.csv` + 12 cases), `mock` + `groq` gateway |
| **02** | Keep one record per enquiry | **Completed** | [02-ticket-management.md](modules/02-ticket-management.md) | **32/32 pytest + live PG & Chrome E2E passed** | Implemented `db/` ORM + Alembic `0001`, `/v1/messages` dedup, `field_history`, `/v1/tickets`, `/v1/quotes`, `Tickets` UI, and verified on Supabase Postgres + Chrome |
| **03** | Protect each business workspace | **Completed** | [03-authentication.md](modules/03-authentication.md) | **38/38 pytest + live PG RLS & Chrome E2E passed** | Implemented `memberships`, `user_sessions`, `workspace_files`, `audit_events`, Alembic `0002` with PG RLS policies, RBAC, worker tool allowlist, Sign-In + Admin/Audit UI |
| **04** | Answer from company documents | **Completed** | [04-rag.md](modules/04-rag.md) | **45/45 pytest + live PG pgvector & Chrome E2E passed** | Implemented `0003_module04_rag_pgvector` (HNSW + GIN FTS + RLS), private file scan/storage, structured/Docling & CSV/PDF parser, incremental section diff re-embedding, hybrid `pgvector`+BM25+RRF+rerank search, conflict/expiry/OCR gating, and `Knowledge` UI |
| **05** | Run tools and approve quotes | **Completed** | [05-agent-workflows.md](modules/05-agent-workflows.md) | **49/49 pytest + live PG & Chrome E2E passed** | Implemented `0004_module05_workflows` (`approvals`, `workflow_runs`, `tool_calls`, `checkpoints`, RLS), single LangGraph coordinator + bounded commercial tools, `fpdf2` quote PDF drafts (`/v1/quotes/{id}/pdf`), snapshot-bound approvals & live rate/stock recheck invalidation, double-click idempotency, and `Tickets` UI trace/PDF controls |
| **06** | Bring messages into one inbox | **Completed** | [06-multimodal.md](modules/06-multimodal.md) | **58/58 pytest + live PG & Chrome E2E passed** | Implemented `0005_module06_multimodal` (`attachments`, `web_chat_sessions`, `chat_stream_events`, `outbox`, RLS), scoped WebChat SSE tokens + `Last-Event-ID`, Gmail reply/signature/loop separation, `faster-whisper` EN/HI/Hinglish STT + audio-preservation fallback, fabric sample GSM/composition gate, signed WhatsApp webhook, transactional outbox + Celery tasks, & unified UI |
| **07** | Give staff a daily workspace | **Completed** | [07-dashboard.md](modules/07-dashboard.md) | **63/63 pytest + live PG & Chrome E2E passed** | Implemented `0006_module07_workspace` (`reminders` + RLS, org required fields/working calendar, merge provenance), `Overview`, `Inbox & Customers` (reminders + undo merge), `Pipeline` (table/stages + transition errors), `Products & Quotes` (CSV preview/commit + rate history + side-by-side diff), `Knowledge & Settings`, keyboard nav & `375px` responsive layout |
| **08** | Keep context small and recoverable | Not Started | [08-memory.md](modules/08-memory.md) | Not Run | Requires Module 07 |
| **09** | Make quality visible | Not Started | [09-evaluation.md](modules/09-evaluation.md) | Not Run | Requires Module 08 |
| **10** | Train a smaller intent model | Not Started | [10-fine-tuning.md](modules/10-fine-tuning.md) | Not Run | Requires Module 09 |
| **11** | Test speed and failure recovery | Not Started | [11-scalability.md](modules/11-scalability.md) | Not Run | Requires Module 09 + chosen model |
| **12** | Deploy a controlled pilot | Not Started | [12-deployment.md](modules/12-deployment.md) | Not Run | Requires Module 11 |

---

## Milestone Log

- **2026-12-22:** Completed **Module 07 (Give staff a daily workspace)** (`0006_module07_workspace` migration adding `reminders` table with RLS, organisation required-fields & business-calendar reminder rules, and merge provenance for undo; `Overview` dashboard counts & filters; `Inbox & Customers` linked contacts, previous enquiries, undo mistaken merge, and 2-business-day follow-up reminders auto-cancelled on buyer reply, opt-out, or close without auto-send; `Enquiry Pipeline` table & stage board with explicit `422` transition explanations; `Products & Quotes` CSV preview/import, quantity breaks, rate history & side-by-side quote diff; `Knowledge & Settings` job tracker, connector health & policy rules; verified on Supabase + Chrome desktop and `375px` mobile).
- **2026-12-22:** Completed **Module 06 (Bring messages into one inbox)** (`0005_module06_multimodal` migration adding `attachments`, `web_chat_sessions`, `chat_stream_events`, `outbox`, `messages.quoted_text`, and tenant RLS policies; scoped WebChat SSE tokens with lossless `Last-Event-ID` reconnect; Gmail inbound reply/signature stripping and auto-reply/loop prevention; `faster-whisper` voice transcription across English/Hindi/Hinglish with uncertain-number flagging and non-destructive failure review; physical fabric sample GSM/composition confirmation gate; HMAC-SHA256 WhatsApp webhook with media-before-process; transactional outbox with manual fallback and timeout reconciliation; no-double-count cross-channel ticket merge; and `Tickets` multimodal Inbox UI).
- **2026-12-22:** Completed **Module 05 (Run tools and approve quotes)** (`0004_module05_workflows` migration adding `approvals`, `workflow_runs`, `tool_calls`, `checkpoints`, quote snapshot/PDF fields, and tenant RLS policies; single stateful LangGraph coordinator routing `check_stock`, `get_rate`, `calculate_quote`, and `search_knowledge` under bounded budgets; deterministic `fpdf2` quote PDF drafts at `/v1/quotes/{id}/pdf`; snapshot-bound approvals & live pre-delivery rate/stock recheck invalidating stale approvals and auto-drafting revised quotes; idempotent approve/send actions; and `Tickets` UI workflow trace & PDF preview).
- **2026-12-22:** Completed **Module 04 (Answer from company documents)** (`0003_module04_rag_pgvector` migration enabling `pgvector` `0.8.2` + HNSW cosine index + GIN FTS index + tenant RLS policies, private file scanner/store, structured/optional-Docling PDF/TXT/CSV parser with 400-token/50-overlap & section chunking, incremental section-diff re-embedding & cache invalidation, hybrid `pgvector` + BM25 + RRF + reranking, conflict/expiry/OCR/missing-rule `needs_review` gating, and Chrome `Knowledge` UI with clickable citations).
- **2026-12-22:** Completed **Module 03 (Protect each business workspace)** (`0002_module03_auth_rls_audit` migration with `memberships`, `user_sessions`, `workspace_files`, `audit_events`, FK indexes & PostgreSQL RLS policies, server-side cookie/bearer sessions with immediate revocation, strict `sales_rep`/`approver`/`admin`/`worker` RBAC boundaries, redacted audit reconstruction, and Sign-In + Admin & Audit UI).
- **2026-12-22:** Implemented **Module 02 (Keep one record per enquiry)** (`db/` SQLAlchemy 2.x models & Alembic migration `0001_module02_initial`, fixture seeding, `/v1/messages` idempotent deduplication, safe cross-channel suggestions, `field_history`, `/v1/tickets` `409` optimistic locking, `/v1/quotes` lifecycle + labelled delivery simulator, and `Tickets` UI workspace).
- **2026-12-22:** Completed **Module 01 (From message to draft quote)** with synthetic textile catalog + 12 labelled enquiries (`fixtures/`), FastAPI prototype API + deterministic Decimal quote calculator + Groq/offline mock gateway (`apps/api/`), React + Vite + Tailwind review panel (`apps/web/`), and 26 passing unit, integration, and acceptance tests (`tests/`).
- **2026-12-22:** Added canonical `EnquiryOS_PRD.pdf` (v1.0) and initialized project governance, architecture, engineering, AI, module, infrastructure, ADR, and experiment documentation.

---

## Resolved Pre-Implementation Decisions

1. **Primary live LLM provider (Module 01):** `Groq` (`groq` Python SDK, default `openai/gpt-oss-20b`) alongside the mandatory offline `mock` fixture adapter.
2. **Module 01 Review Panel UI:** `apps/web` (Vite + React + TypeScript + Tailwind CSS).
3. **Local runtime tooling on Windows:** `uv` (Python `>=3.12`) + `npm` (`apps/web`).
