# Changelog

All notable changes to **EnquiryOS** will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once releases begin.

---

## [Unreleased]

### Added
- **Module 06 (Bring messages into one inbox):**
  - Database schema ([db/models.py](db/models.py)) and Alembic migration `0005_module06_multimodal` adding `attachments`, `web_chat_sessions`, `chat_stream_events`, `outbox`, `messages.quoted_text`, `messages.metadata_json`, and RLS policies.
  - Private multimodal attachment store and security scanner ([apps/api/knowledge/storage.py](apps/api/knowledge/storage.py), [apps/api/integrations/channels/media.py](apps/api/integrations/channels/media.py)) enforcing tenant/ticket download access and mandatory staff confirmation of physical fabric sample composition and GSM.
  - Multilingual voice transcription & uncertain-number flagging powered by `faster-whisper` ([apps/api/integrations/channels/voice.py](apps/api/integrations/channels/voice.py)) preserving original audio and keeping tickets open for manual review on STT failure.
  - Normalized channel adapters for scoped Website Chat SSE (`Last-Event-ID` reconnect) ([web_chat.py](apps/api/integrations/channels/web_chat.py)), Gmail inbound reply/signature stripping & loop protection ([email_adapter.py](apps/api/integrations/channels/email_adapter.py)), and signed WhatsApp Business webhooks ([whatsapp.py](apps/api/integrations/channels/whatsapp.py)).
  - Transactional delivery outbox with timeout reconciliation and offline manual send queue ([outbox.py](apps/api/integrations/outbox.py)), no-double-count cross-channel ticket merge ([ticket_service.py](apps/api/enquiries/ticket_service.py)), HTTP routes ([routes_channels.py](apps/api/routes_channels.py)), and Celery background task wrappers ([workers/tasks.py](workers/tasks.py)).
  - Multimodal Inbox controls (channel switcher, attachment upload, WebChat SSE widget, transcript & sample confirmation card, separated email quotes, outbox manual/reconcile actions) in `apps/web/` ([TicketsWorkspace.tsx](apps/web/src/components/TicketsWorkspace.tsx)).
  - Unit, integration, and Module 06 acceptance tests (`tests/unit/test_module06_channels_media.py`, `tests/integration/test_module06_multimodal.py`, `tests/e2e/test_module06_acceptance.py`).
- **Module 05 (Run tools and approve quotes):**
  - Database schema ([db/models.py](db/models.py)) and Alembic migration `0004_module05_workflows` adding `approvals`, `workflow_runs`, `tool_calls`, `checkpoints`, quote snapshot/PDF metadata (`discount_total`, `pdf_object_key`, `approval_snapshot_hash`, `approved_recipient`, `terms_summary`), and RLS policies.
  - Bounded LangGraph commercial workflow ([apps/api/workflow/graph.py](apps/api/workflow/graph.py)) and server-validated commercial tools ([apps/api/workflow/tools.py](apps/api/workflow/tools.py), [apps/api/workflow/schemas.py](apps/api/workflow/schemas.py)) covering intent classification, `check_stock`, `get_rate`, `calculate_quote`, and `search_knowledge` with durable run/tool/checkpoint persistence and `/v1/workflows` endpoints.
  - Deterministic `fpdf2` quote PDF generator ([apps/api/quotes/pdf_generator.py](apps/api/quotes/pdf_generator.py)) and tenant-scoped `GET /v1/quotes/{quote_id}/pdf` endpoint ([apps/api/routes_v1.py](apps/api/routes_v1.py), [apps/api/knowledge/storage.py](apps/api/knowledge/storage.py)).
  - Snapshot-bound quote approval and live pre-delivery rate/stock recheck ([apps/api/quotes/quote_service.py](apps/api/quotes/quote_service.py)) preventing stale-approval dispatch (recording a `blocked` audit/approval entry, drafting a revised quote version, and returning `409 Conflict`) alongside double-click idempotent approve/send handling.
  - Workflow trace card, snapshot binding display, and inline `PDF` viewer button in `apps/web/` ([TicketsWorkspace.tsx](apps/web/src/components/TicketsWorkspace.tsx), [api.ts](apps/web/src/services/api.ts), [enquiry.ts](apps/web/src/types/enquiry.ts)).
  - Unit, LangGraph integration, and Module 05 acceptance tests (`tests/unit/test_module05_tools_pdf.py`, `tests/integration/test_module05_langgraph.py`, `tests/e2e/test_module05_acceptance.py`).
- **Module 04 (Answer from company documents):**
  - Database schema ([db/models.py](db/models.py)) and Alembic migration `0003_module04_rag_pgvector` enabling `pgvector` (`vector(1024)`), HNSW cosine + GIN FTS indexes, and RLS tenant isolation across `documents`, `document_versions`, `ingestion_jobs`, `document_chunks`, and `rag_answer_cache`.
  - Validated upload scanner and private storage abstraction ([apps/api/knowledge/storage.py](apps/api/knowledge/storage.py)), structured/optional-Docling PDF/TXT/CSV parser ([apps/api/knowledge/parser.py](apps/api/knowledge/parser.py)) with OCR uncertainty flags, 400-token/50-overlap & section chunking, BGE-compatible embedder & reranker ([apps/api/knowledge/embedder.py](apps/api/knowledge/embedder.py), [apps/api/knowledge/reranker.py](apps/api/knowledge/reranker.py)).
  - Versioned incremental indexing and hybrid search service ([apps/api/knowledge/service.py](apps/api/knowledge/service.py)) and routes ([apps/api/routes_knowledge.py](apps/api/routes_knowledge.py)) covering `/v1/documents`, `/v1/jobs/{id}`, `/v1/documents/{id}/chunks/{chunk_id}`, and `/v1/search` (`pgvector` + BM25 + RRF + reranking, expiry/conflict/OCR/missing-evidence `"needs review"` gating, cache invalidation, and untrusted passage fencing).
  - `Knowledge` UI tab in `apps/web/` ([KnowledgeWorkspace.tsx](apps/web/src/components/KnowledgeWorkspace.tsx)) with file/sample upload, version tracking, hybrid Q&A search, and click-to-view excerpt cards, plus [company_shipping_policy_v1.txt](fixtures/company_shipping_policy_v1.txt).
  - Unit, security/scope integration, and Module 04 acceptance tests (`tests/unit/test_module04_parser_storage.py`, `tests/integration/test_module04_rag_security.py`, `tests/e2e/test_module04_acceptance.py`).
- **Module 03 (Protect each business workspace):**
  - Database schema ([db/models.py](db/models.py)) and Alembic migration `0002_module03_auth_rls_audit` adding `memberships`, `user_sessions`, `workspace_files`, `audit_events`, organisation retention/send policy fields, covering FK indexes, and PostgreSQL Row-Level Security (`tenant_isolation_*`) policies across all tenant tables.
  - Hardened session authentication ([apps/api/auth/context.py](apps/api/auth/context.py)), PBKDF2-SHA256 password hashing ([apps/api/auth/passwords.py](apps/api/auth/passwords.py)), redacted audit logging ([apps/api/auth/audit.py](apps/api/auth/audit.py)), and scoped worker tool runner ([apps/api/auth/worker.py](apps/api/auth/worker.py)) re-verifying tenant ownership and allowlists on execution.
  - Enforced workspace and role boundaries across `/v1/auth/*`, `/v1/admin/*`, `/v1/files/*`, `/v1/rates/*`, `/v1/audit-events`, `/v1/messages`, `/v1/tickets/*`, and `/v1/quotes/*` (`sales_rep` assigned-ticket isolation, `approver` approval/dispatch authority, `admin` explicit `can_approve_quotes` gate, instant mid-session revocation).
  - Workspace Sign-In card, role-gated ticket controls, and `Admin & Audit` governance workspace in `apps/web/`.
  - Unit, RBAC integration, and Module 03 acceptance tests covering cross-tenant isolation (`Supplier A` vs `Supplier B`), mid-session revocation, and credential-free audit reconstruction (`tests/unit/test_module03_auth_worker.py`, `tests/integration/test_module03_rbac.py`, `tests/e2e/test_module03_acceptance.py`).
- **Module 02 (Keep one record per enquiry):**
  - SQLAlchemy 2.x ORM schema ([db/models.py](db/models.py)) and Alembic migration `0001_module02_initial` ([db/migrations/](db/migrations/)) covering `organisations`, `users`, `customers`, `products`, `variants`, `inventory_snapshots`, `rate_versions`, `tickets`, `messages`, `field_history`, `quotes`, and `quote_lines`.
  - Idempotent fixture seeding ([db/seed.py](db/seed.py)) loading default organisation/users and `fixtures/products.csv` on startup.
  - Persistent `/v1/messages` idempotent ingestion deduplicating on `(organisation_id, channel, provider_message_id)`, exact thread matching, non-auto-merging cross-channel suggestions, closed-ticket reopen prompts, `500 -> 600` buyer correction tracking in `field_history`, and stale quote invalidation.
  - `/v1/tickets` and `/v1/tickets/{id}` with `expected_revision` optimistic locking (`409 Conflict`) and lifecycle transition validation (`422`), plus `/v1/quotes`, `/v1/quotes/{id}/approve`, and `/v1/quotes/{id}/send` (labelled delivery simulator).
  - `Tickets` workspace view in `apps/web` alongside `Quick Prototype`.
  - Module 02 integration and acceptance tests (`tests/integration/test_module02_tickets.py`, `tests/e2e/test_module02_acceptance.py`).
- **Module 01 (From message to draft quote):**
  - Synthetic textile product catalog (`fixtures/products.csv`) with SKU, attributes, stock timestamps, and `Decimal` unit rates, plus `12` labelled sample enquiries (`fixtures/enquiries.json`).
  - FastAPI prototype API (`apps/api/main.py`) with `X-Correlation-ID` propagation, standardized error JSON responses, `/health`, `/v1/prototype/fixtures`, `/v1/prototype/process-enquiry`, and `/v1/prototype/recalculate`.
  - Deterministic deadline normalization (`apps/api/enquiries/deadline.py`), required-field validation, size-total mismatch checks, untrusted-input directive detection, and concise clarification generation (`apps/api/enquiries/decision.py`).
  - Deterministic `Decimal` quote calculator (`apps/api/quotes/calculator.py`) with explicit unconfirmed freight/tax/delivery exclusions, stock shortfall warnings, and disabled Send gate.
  - Provider-agnostic LLM extraction gateway (`apps/api/integrations/llm/gateway.py`) with mandatory offline `mock` adapter, live `groq` SDK adapter (`openai/gpt-oss-20b` default), XML untrusted-input fencing, and timeout degradation retaining the raw buyer message.
  - React + TypeScript + Vite + Tailwind CSS Review Panel (`apps/web/`) with acceptance presets, fixture selector, highlighted evidence spans, editable extracted fields, deterministic recalculation, and catalog reference drawer.
  - Automated unit, integration, and Module 01 acceptance tests (`tests/unit/`, `tests/integration/`, `tests/e2e/`).
- Initialized repository documentation structure across root governance files, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/DESIGN.md`, `docs/TECH_STACK.md`, `docs/ROADMAP.md`, and `docs/PROGRESS.md`.
- Added engineering specifications (`docs/engineering/`), AI subsystem specifications (`docs/ai/`), 12 sequential module build specs (`docs/modules/`), infrastructure guides (`docs/infrastructure/`), initial ADRs (`docs/decisions/`), and experiment tracking templates (`docs/experiments/`).
- Preserved canonical v1.0 specification in `EnquiryOS_PRD.pdf`.
