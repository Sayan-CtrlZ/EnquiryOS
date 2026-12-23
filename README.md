<div align="center">

# EnquiryOS

**Enterprise Multimodal AI Platform for B2B Enquiry Intake, Knowledge-Grounded Responses, Deterministic Quotation, and Human-Approved Operations**

[![Live Deployment](https://img.shields.io/badge/Live_Production-Vercel_%2B_Supabase-000000?style=for-the-badge&logo=vercel)](https://enquiryos-blond.vercel.app)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-18181b?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-1.0.0-18181b?style=for-the-badge&logo=fastapi&logoColor=white)](apps/api/main.py)
[![React 19](https://img.shields.io/badge/React_19-TypeScript_%2B_Vite-18181b?style=for-the-badge&logo=react&logoColor=white)](apps/web/package.json)
[![PostgreSQL pgvector](https://img.shields.io/badge/PostgreSQL-pgvector_%2B_RLS-18181b?style=for-the-badge&logo=postgresql&logoColor=white)](db/models.py)

**[Live Application](https://enquiryos-blond.vercel.app)** · **[API Health Check](https://enquiryos-blond.vercel.app/health)** · **[System Architecture](docs/ARCHITECTURE.md)** · **[Tech Stack](docs/TECH_STACK.md)** · **[API Contract](docs/engineering/API.md)** · **[Pilot Runbook](docs/PILOT_RUNBOOK.md)**

</div>

---

## Executive Overview

Commercial suppliers and B2B exporters receive buyer enquiries scattered across **website live chat, email threads, voice notes, sample photographs, PDFs, and messaging channels**. Historically, operations staff manually parse unstructured requests, cross-check inventory spreadsheets and rate sheets, calculate tier pricing, answer policy questions, and manage follow-ups—resulting in slow quote turnaround, calculation drift, and missed buyer deadlines.

**EnquiryOS** is a complete, end-to-end production operations platform built across **12 verified engineering modules**. It unifies every incoming customer interaction into a single multi-tenant, database-backed enquiry lifecycle—combining structured LLM extraction, hybrid vector/keyword RAG, stateful tool workflows, deterministic financial arithmetic, and revision-bound human approvals.

> **Production Scope & Sample Data Design:** EnquiryOS runs end-to-end in production on **Vercel Fluid Compute** + **Supabase PostgreSQL (`pgvector` & Row-Level Security)** + **Groq (`openai/gpt-oss-20b`)** + **Vite React SPA**. Synthetic B2B textile catalog SKUs, tier rate tables, sample buyer enquiries (`fixtures/`), and versioned evaluation suites (`evals/`) are cleanly retained alongside live tenant operations so teams can validate pipelines, inspect deterministic math, and run reproducible CI regressions with zero customer PII exposure.

---

## Core Architectural Invariants

EnquiryOS enforces strict boundaries between probabilistic AI components and mission-critical commercial operations:

1. **Zero LLM-Computed Pricing or Stock Reservation:** AI models never set unit rates, compute totals, apply discounts, or reserve inventory. All quotation math executes in validated Python services using fixed-precision `Decimal` arithmetic directly against versioned PostgreSQL tables (`products`, `variants`, `inventory_snapshots`, `rate_versions`).
2. **Defense-in-Depth Multi-Tenant Isolation:** Every business table enforces `organisation_id` scoping backed by **PostgreSQL Row-Level Security (RLS)** (`0002`–`0011` migrations), server-derived session contexts (`HttpOnly; Secure; SameSite=lax`), `(organisation_id, model, sha256)` cache keys, and tenant-prefixed private object storage.
3. **Untrusted Content Boundary:** Uploaded PDFs, spreadsheets, audio transcripts, emails, and buyer messages are treated as untrusted data. Prompt-injection payloads cannot escalate roles, bypass RBAC (`sales_rep` vs `approver` vs `admin`), or invoke unauthorized tools.
4. **Revision-Bound Approvals & Idempotent Delivery:** Mutable resources enforce optimistic locking (`expected_revision` / `409 Conflict`). Any ticket edit or live stock/rate shift automatically invalidates prior quote approvals. Outbound deliveries serialize through a transactional outbox gated by idempotency keys and an instant `PilotControl` kill switch.
5. **Traceability & Honest Abstention:** Extracted specifications bind to exact source message evidence spans (`field_history`), policy answers bind to verified document chunks (`document_id`, `version_id`, page/row citation), and missing, OCR-uncertain, or expired rules trigger explicit `"needs_review"` escalation rather than speculation.

---

## What Has Been Built (Modules 01–12)

EnquiryOS ships as an integrated full-stack system with **11 role-aware operational workspaces**, **12 domain service packages**, **11 versioned PostgreSQL Alembic migrations**, and **93 passing automated tests**.

| Pillar | Modules | Delivered Production Capabilities | Key Implementation |
|---|---|---|---|
| **Multimodal Intake & Deduplication** | M01, M02, M06 | Structured LLM field extraction (`Groq openai/gpt-oss-20b` + offline deterministic adapter), timezone-aware relative deadline parsing, size-split & conflict checks, idempotent ingestion on `(organisation_id, channel, provider_message_id)`, immutable `field_history` evidence spans, WebChat SSE (`Last-Event-ID`), Gmail reply/signature stripping & loop protection, `faster-whisper` EN/HI/Hinglish STT, fabric sample GSM/composition confirmation gate, and HMAC-SHA256 WhatsApp webhooks | [apps/api/enquiries/](apps/api/enquiries/) · [apps/api/integrations/](apps/api/integrations/) · [apps/api/routes_channels.py](apps/api/routes_channels.py) |
| **Multi-Tenant Security & Audit** | M03 | Server-side cookie & bearer session lifecycle with instant revocation, RBAC hierarchy (`sales_rep`, `approver`, `admin`), PostgreSQL RLS enforcement across all business tables, worker tool allowlists, and redacted append-only audit reconstruction (`audit_events`) | [apps/api/auth/](apps/api/auth/) · [apps/api/routes_admin.py](apps/api/routes_admin.py) · [db/migrations/versions/0002_module03_auth_rls_audit.py](db/migrations/versions/0002_module03_auth_rls_audit.py) |
| **Hybrid Knowledge RAG** | M04 | Private file validation & storage, structured parsing (`Docling` / PDF / CSV / TXT) with 400-token + section chunking, SHA-256 section-diff incremental re-embedding (`99.67%` chunk reuse on 300-section probe), `pgvector` HNSW cosine + PostgreSQL GIN FTS BM25 + RRF + BGE reranking, and expired/conflict/OCR abstention gating | [apps/api/knowledge/](apps/api/knowledge/) · [apps/api/routes_knowledge.py](apps/api/routes_knowledge.py) |
| **LangGraph Workflows & Quoting** | M05 | Single stateful LangGraph coordinator orchestrating bounded commercial tools (`check_stock`, `get_rate`, `calculate_quote`, `search_knowledge`), exact `Decimal` tier/discount pricing (`EXPORT10`, `VOLUME5`), `fpdf2` PDF quote generation (`/v1/quotes/{id}/pdf`), snapshot-bound approvals, live rate/stock recheck invalidation, and double-click send idempotency | [apps/api/workflow/](apps/api/workflow/) · [apps/api/quotes/](apps/api/quotes/) · [apps/api/routes_v1.py](apps/api/routes_v1.py) |
| **Staff Operations & Memory** | M07, M08 | Daily operations suite (`Overview`, `Inbox`, `Pipeline`, `Products & Quotes`, `Knowledge`, `Admin & Audit`, `Enquiry Simulator`), 2-business-day calendar reminders auto-cancelled on reply/opt-out/close, CSV catalog import preview, undo mistaken ticket merge, `4,000`-token context packer (`700/800/1000/1500`), rolling summaries, customer preference CRUD with cache purge, and crash-safe PG/Redis checkpoint recovery | [apps/api/workspace/](apps/api/workspace/) · [apps/api/memory/](apps/api/memory/) · [apps/web/src/components/](apps/web/src/components/) |
| **LLMOps Evals & Intent Routing** | M09, M10 | Versioned `100`-case eval suite & disjoint `24`-case dev split (`evals/`), single-variable retrieval & grounding ablations, stale-policy regression detection, deployment blocks & human release sign-off, `1,500`-sample leak-free 10-class intent corpus, TF-IDF + Logistic Regression, Hosted LLM proxy, Compact PyTorch/HF BERT (FP32 & Dynamic INT8), PEFT LoRA study, and validation-frozen `route_only` classifier | [apps/api/evals/](apps/api/evals/) · [apps/api/intent_routing/](apps/api/intent_routing/) · [evals/](evals/) |
| **Resilience & Pilot Governance** | M11, M12 | Isolated Celery queues (`default` / `media` / `dlq`), per-org RPM & backpressure `429` quotas, `(org, model, sha256)` embedding cache, Prometheus `/metrics` + alert rules, staged `1/10/50` concurrency & 5 recovery drills, instant external-send kill switch, DLQ failed-job recovery, quote evidence tracer, verifiable multi-store erasure, and isolated backup-restore drills | [apps/api/scalability/](apps/api/scalability/) · [apps/api/pilot/](apps/api/pilot/) · [workers/tasks.py](workers/tasks.py) |

---

## System & Cloud Architecture

EnquiryOS uses a **modular monolith** paired with **decoupled asynchronous workers**—enabling both zero-ops serverless deployment on **Vercel + Supabase** and full container orchestration via **Docker Compose**.

```mermaid
flowchart TB
    subgraph Clients["Multimodal Intake & Staff Workspace"]
        UI["React 19 + TypeScript SPA<br/>(11 Role-Aware Workspaces)"]
        Channels["WebChat SSE · Gmail · Voice (Audio)<br/>Fabric Photos · WhatsApp Webhook"]
    end

    subgraph Vercel["Vercel Edge CDN + Python 3.12 Fluid Compute (api/index.py · bom1)"]
        CDN["Static SPA Distribution<br/>(apps/web/dist)"]
        API["FastAPI Application & Auth/RBAC<br/>(X-Correlation-ID · Optimistic 409 Locking)"]
        Core["Domain Services<br/>Enquiries · Quotes (Decimal) · Workspace · Pilot Kill Switch"]
        LangGraph["LangGraph Coordinator & 4K Context Packer<br/>(check_stock · get_rate · calculate_quote · search_knowledge)"]
        RAG["Hybrid RAG Engine<br/>(pgvector HNSW + GIN BM25 + RRF + Rerank)"]
    end

    subgraph Data["Managed Data & Object Storage"]
        Supabase[("Supabase PostgreSQL 17 + pgvector<br/>RLS Enabled · Migrations 0001–0011<br/>Tickets · FieldHistory · Rates · Audits · Checkpoints")]
        S3[("Private Object Store<br/>MinIO / S3 / /tmp Ephemeral<br/>PDFs · Audio · Samples")]
    end

    subgraph Workers["Async Processing, AI Inference & Telemetry"]
        Redis[("Redis Broker & Cache<br/>Run Progress · (org, model, sha256) Vectors")]
        Celery["Celery Queues<br/>default · media (Docling / faster-whisper) · dlq"]
        LLM["Groq LLM Gateway (openai/gpt-oss-20b)<br/>+ 10-Class Intent Router"]
        Metrics["Observability & CI Gates<br/>Prometheus /metrics · Alerts · Audit Trail"]
    end

    UI -->|Same-Origin HTTPS + Secure Cookies| CDN
    UI -->|/v1/* · /health · /metrics| API
    Channels --> API
    API --> Core
    Core --> LangGraph
    Core --> RAG
    LangGraph --> LLM
    LangGraph --> Core
    Core -->|NullPool Pooler / QueuePool + SET LOCAL org| Supabase
    RAG -->|Tenant + Active Version Pre-Filter| Supabase
    Core --> S3
    Core -->|Transactional Outbox| Redis
    Redis --> Celery
    Celery --> Core
    API --> Metrics
```

### Dual Production Deployment Topologies

| Deployment Mode | Ideal Use Case | Runtime Layout | Pooling & Storage Strategy |
|---|---|---|---|
| **Single-Project Cloud (Live)** | Zero-ops production SaaS preview & cloud operations ([enquiryos-blond.vercel.app](https://enquiryos-blond.vercel.app)) | **Vercel** serves `apps/web/dist` at the edge and runs FastAPI (`api/index.py`) on Python 3.12 Fluid Compute (`bom1` Mumbai, `maxDuration: 60s`), talking same-origin over HTTPS to **Supabase (`ap-south-1`)** | `VERCEL=1` auto-configures `DB_USE_NULLPOOL=true` over Supabase's IPv4 Session Pooler (`:5432`), `SESSION_COOKIE_SECURE=true`, `/tmp` scratch storage, and eager workflow execution |
| **Dedicated Enterprise Stack** | High-volume asynchronous voice/OCR workloads & private VPC hosting ([infra/docker-compose.yml](infra/docker-compose.yml)) | Separated `web`, stateless `api`, dedicated `worker-default` (`-Q default`), GPU/CPU `worker-media` (`-Q media` running `Docling`, `faster-whisper`, `BGE-M3`), `postgres` (`pgvector`), `redis`, `minio`, and HTTPS `nginx` | Persistent `QueuePool` (`pool_size=10`, `max_overflow=20`), distributed Redis embedding/progress cache, S3-backed media retention, and Prometheus scrape alerts ([infra/prometheus/alerts.yml](infra/prometheus/alerts.yml)) |

---

## Technology Stack

| Layer | Technologies | Architectural Role |
|---|---|---|
| **Frontend Workspace** | React 19, TypeScript 5.8, Vite 7, Tailwind CSS v4, `shadcn/ui`, Radix UI, Geist Variable Font, Lucide Icons | 11 role-scoped workspaces, shimmer skeletons, tenant-aware SWR/cookie state cache, evidence span highlighter, and dark/light monochrome UI |
| **Backend API & Domain** | Python 3.12+, FastAPI (`1.0.0`), Pydantic v2, Pydantic Settings, `uvicorn`, `fpdf2`, `python-multipart` | Strict schema validation, correlation ID propagation, domain errors, deterministic `Decimal` quoting engine, and PDF draft generation |
| **AI Agents & LLMs** | LangGraph `1.0+`, Groq SDK (`openai/gpt-oss-20b`), Custom 4K Budget Packer, Deterministic Offline Adapter | Stateful tool orchestration, checkpoint crash recovery, evidence-bound extraction, relative deadline resolution, and offline CI determinism |
| **RAG, NLP & Multimodal** | `pgvector` (HNSW cosine), PostgreSQL GIN FTS (`rank-bm25`), `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, `Docling`, `pypdf`, `faster-whisper` | Incremental section-hash indexing, hybrid retrieval with RRF + cross-encoder reranking, multilingual voice transcription, and policy citation checks |
| **ML Classification Ladder** | `scikit-learn` (TF-IDF + LogReg), PyTorch, Hugging Face `Transformers`, `PEFT` (LoRA + Dynamic INT8) | Cost/latency benchmarking across 10 buyer intent classes with validation-frozen confidence thresholds (`tau=0.75`) and `route_only` safety bounds |
| **Data, Cache & Queues** | Supabase / PostgreSQL (`psycopg` v3), SQLAlchemy `2.x`, Alembic (`0001`–`0011`), Redis, Celery `5.4+`, MinIO / S3 | Row-Level Security multi-tenancy, optimistic locking, transactional delivery outbox, `default`/`media`/`dlq` queues, and private asset storage |
| **Cloud, Security & CI/CD** | Vercel Fluid Compute, Docker Compose, Nginx TLS, Prometheus `/metrics`, GitHub Actions, `ruff`, `mypy`, `pyrefly`, `pytest` | Zero-secret-leak static checks, Alembic upgrade/downgrade verification, multi-tenant isolation tests, and rollback-safe cloud deploys |

---

## Live Workspace Capabilities (`apps/web`)

1. **Overview** — Real-time operational queue KPIs (`New`, `Waiting`, `Overdue`, `Awaiting Approval`, `Closed`), assignee/channel/date filters, and direct ticket drill-down.
2. **Inbox** — Split-screen multimodal workspace displaying inbound channel threads (WebChat SSE, Email, Voice transcript, Fabric Sample, WhatsApp), immutable `field_history` evidence click-highlights, 4K context memory inspector, buyer preference controls, follow-up reminders, and undoable merge/unmerge actions.
3. **Pipeline** — Searchable Kanban stage board and table tracking owner, SLA age, deadlines, and stage transition rules (`422` guardrails).
4. **Products & Quotes** — Live catalog inventory snapshots, warehouse counts, tiered rate versions (`EXPORT10`, `VOLUME5`), CSV validation preview & atomic import, side-by-side quote revision diffs, `fpdf2` PDF download, and approval/send workflows.
5. **Knowledge** — Document upload, async ingestion job monitor, active version lineage, hybrid search (`vector` / `bm25` / `hybrid` / `hybrid_rerank`), and clickable source citations.
6. **Quality & Evals** — 100-case evaluation runner, retrieval/grounding ablation suite, stale-policy regression tester, deployment safety gates, human release sign-off, and redacted failure trace reviewer.
7. **Intent Routing** — Manifest viewer for the 1,500-sample 10-class intent benchmark, TF-IDF vs. BERT/INT8/LoRA comparisons, threshold controls, and live `route_only` testing.
8. **Scale & Recovery** — Staged `1x / 10x / 50x` load runner, parallel read vs. embedding cache A/B probe, 5-scenario crash/retry/outbox drill runner, and DLQ job monitor.
9. **Pilot & Ops *(Approver/Admin)*** — Rollout gate selector (`shadow` → `draft_only` → `limited_approved_sends` → `manual_revert`), instant outbound kill switch, DLQ failed-job recovery, quote evidence tracer, verifiable erasure across DB/storage/vectors/cache, isolated backup restoration drill, and named-owner issue tracker (`PLT-001`, `PLT-002`).
10. **Admin & Audit *(Admin/Approver View)*** — Staff role policies, required fields & working calendar configuration, channel health, and redacted `audit_events` explorer.
11. **Enquiry Simulator** — Interactive zero-friction workspace tester showcasing real-time Groq structured extraction, deterministic `Decimal` calculation, evidence highlighting, and catalog lookup against synthetic buyer scenarios.

---

## Repository Structure

```text
EnquiryOS/
├── api/                         # Vercel Python 3.12 ASGI entrypoint (api/index.py)
├── apps/
│   ├── api/                     # FastAPI server & 12 domain packages (auth, enquiries, knowledge,
│   │                            #   workflow, quotes, integrations, workspace, memory, evals,
│   │                            #   intent_routing, scalability, pilot)
│   └── web/                     # React 19 + TypeScript + Vite + shadcn/ui SPA
├── workers/                     # Celery worker tasks (`default`, `media`, `dlq` queues)
├── db/
│   ├── models.py                # Multi-tenant SQLAlchemy 2.x ORM schema
│   ├── session.py               # NullPool (serverless) & QueuePool (server) engine factories
│   ├── seed.py                  # Deterministic workspace, SKU, rate, policy & role seeder
│   └── migrations/versions/     # Alembic schema migrations 0001 through 0011 (+ PG RLS policies)
├── fixtures/                    # Synthetic textile SKUs, tier rates & 12 labelled test enquiries
├── evals/                       # 100-case eval suite, 24-case dev split & 1,500-sample intent corpus
├── tests/
│   ├── unit/                    # Deterministic math, deadline parsing, budgeter & resilience tests
│   ├── integration/             # PG RLS multi-tenant isolation, RBAC, RAG, workflows & pilot APIs
│   └── e2e/                     # Modules 01–12 end-to-end acceptance suites
├── infra/                       # Multi-stage Dockerfiles, Compose stack, Prometheus alerts & HTTPS Nginx
├── docs/                        # PRD, architecture, engineering contracts, ADRs, runbooks & benchmarks
├── vercel.json                  # Unified single-project SPA + Python Fluid Compute routing config
└── pyproject.toml               # uv-managed Python dependencies & strict ruff/mypy quality gates
```

---

## Verified Benchmarks & Release Quality

Every module passes strict CI static checks, Postgres migration smoke tests (`upgrade` / `downgrade` / `upgrade`), and automated acceptance suites (**verified on commit `b6b3f6d` and live Supabase PostgreSQL**):

- **Automated Verification (`93/93` Passed):** `ruff` (0 issues), `mypy --strict` (0 errors across `149` source files), `pyrefly` (0 errors), `pytest` (`93 passed`), and Vite TypeScript/ESLint/production bundle (`3.13s`).
- **Evaluation & Grounding (`evals/suite_v1.json`, `N=100`, `mock` extractor on Supabase PG):** `100/100` case pass, `0` pricing/isolation/bypass regressions, `1.0000` `Recall@5`, and `100%` grounded citation accuracy in `grounded` mode vs. `10.71%` under ungrounded `direct` prompting.
- **Scale & Fault Recovery (`M11-LOAD-01` / `M11-OPT-01` / `M11-IDX-01`):** `5/5` crash, `429` retry, DLQ quarantine, outbox timeout reconciliation, and quota drills passed with `0` duplicate tickets or sends; tenant `(organisation_id, model, sha256)` embedding cache + parallel reads lifted repeated query throughput from `5.69 RPS` (`p95 = 199.77 ms`) to `203.57 RPS` (`p95 = 0.37 ms`) while bypassing cache for live approval stock checks; `300`-section policy update achieved `99.67%` chunk reuse.
- **Pilot Readiness & Transparent Limits:** Isolated backup restoration drill verified (`bkp_a79e4baabc`, matching SHA-256 `9e626ada71ec`). Per project rigor policy, unresolved targets remain explicitly tracked: compact CPU BERT intent routing (`routed Macro-F1 = 0.8383`) stays documented below the `0.90` target (`FA-004`, [FAILURE_ANALYSIS.md](docs/experiments/FAILURE_ANALYSIS.md)), and live external supplier field validation (`PLT-001`) plus 5-minute sustained live Groq concurrency soak remain pending prior to lifting Shadow Mode.

---

## Getting Started

### Option 1 — Vercel + Supabase Cloud Production (Current Live Topology)

1. Import `Sayan-CtrlZ/EnquiryOS` in Vercel with **Root Directory `./`** ([vercel.json](vercel.json) handles the Vite build, Python `api/index.py` bundling, and rewrites).
2. Configure production environment variables in Vercel Project Settings (never commit `.env`):
   ```ini
   APP_ENV=production
   DATABASE_URL=postgresql+psycopg://<pooler_user>:<url_encoded_password>@<pooler_host>:5432/postgres
   AUTH_SECRET_KEY=<32+_byte_random_hex_secret>
   MODEL_PROVIDER=groq
   GROQ_API_KEY=<your_groq_api_key>
   GROQ_MODEL=openai/gpt-oss-20b
   ENABLE_EXTERNAL_SENDS=false
   SESSION_COOKIE_SECURE=true
   DB_USE_NULLPOOL=true
   CELERY_TASK_ALWAYS_EAGER=true
   ```
3. Run schema migrations once against your Supabase PostgreSQL instance:
   ```powershell
   uv run alembic upgrade head
   ```

### Option 2 — Full Containerized Stack (API + Dedicated Media Workers + MinIO + Redis + pgvector)

```powershell
Copy-Item .env.example .env
docker compose -f infra/docker-compose.yml up --build -d
```

### Option 3 — Local Development & Full Verification Suite

```powershell
# 1. Configure environment (keep .env untracked)
Copy-Item .env.example .env

# 2. Backend installation, PostgreSQL migrations & API server
uv sync --all-groups --extra ml-tuning
uv run alembic upgrade head
uv run uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000

# 3. Frontend workspace (second terminal)
cd apps\web
npm ci
npm run dev

# 4. Run full verification & static analysis gates
uv run ruff check api apps db workers tests
uv run mypy api apps db workers tests
uvx pyrefly check api apps db workers tests --python-interpreter-path .venv\Scripts\python.exe
uv run pytest
npm --prefix apps/web run typecheck && npm --prefix apps/web run lint && npm --prefix apps/web run build
```

**Seeded Workspace Verification Accounts** *(synthetic non-PII tenant accounts created by `db/seed.py`)*:
- **Administrator:** `admin@enquiryos.local` / `enquiryos-dev-pass`
- **Operations Lead / Approver:** `lead@enquiryos.local` / `enquiryos-dev-pass`
- **Sales Representative:** `rep@enquiryos.local` / `enquiryos-dev-pass`

---

## Enterprise Documentation Directory

| Domain | Documents |
|---|---|
| **Architecture & Planning** | [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Tech Stack](docs/TECH_STACK.md) · [Design System](docs/DESIGN.md) · [Roadmap](docs/ROADMAP.md) · [Progress](docs/PROGRESS.md) |
| **Engineering Contracts** | [API Reference](docs/engineering/API.md) · [Database & RLS](docs/engineering/DATABASE.md) · [Authentication](docs/engineering/AUTHENTICATION.md) · [Error Handling](docs/engineering/ERROR_HANDLING.md) · [Coding Standards](docs/engineering/CODING_STANDARDS.md) · [Security](docs/engineering/SECURITY.md) |
| **AI & MLOps Specs** | [LLM Gateway](docs/ai/LLM.md) · [Hybrid RAG](docs/ai/RAG.md) · [LangGraph Agents](docs/ai/AGENTS.md) · [4K Context Memory](docs/ai/MEMORY.md) · [Tool Calling](docs/ai/TOOL_CALLING.md) · [Prompts](docs/ai/PROMPTS.md) · [Evaluations](docs/ai/EVALUATION.md) · [Fine-Tuning](docs/ai/FINE_TUNING.md) · [Optimization](docs/ai/OPTIMIZATION.md) |
| **Infrastructure & Operations** | [Deployment Guide](docs/infrastructure/DEPLOYMENT.md) · [Local Setup](docs/infrastructure/LOCAL_SETUP.md) · [CI/CD Pipeline](docs/infrastructure/CI_CD.md) · [Monitoring & Metrics](docs/infrastructure/MONITORING.md) · [Pilot Runbook](docs/PILOT_RUNBOOK.md) · [Model Card](docs/ai/MODEL_CARD.md) |
| **Module Specs (`01–12`)** | [01 Intake](docs/modules/01-enquiry-processing.md) · [02 Tickets](docs/modules/02-ticket-management.md) · [03 Auth/RLS](docs/modules/03-authentication.md) · [04 RAG](docs/modules/04-rag.md) · [05 Workflows](docs/modules/05-agent-workflows.md) · [06 Multimodal](docs/modules/06-multimodal.md) · [07 Workspace](docs/modules/07-dashboard.md) · [08 Memory](docs/modules/08-memory.md) · [09 Evals](docs/modules/09-evaluation.md) · [10 Intent](docs/modules/10-fine-tuning.md) · [11 Scale](docs/modules/11-scalability.md) · [12 Pilot](docs/modules/12-deployment.md) |
| **Benchmarks & ADRs** | [Benchmarks](docs/experiments/BENCHMARKS.md) · [Model Comparison](docs/experiments/MODEL_COMPARISON.md) · [Cost Analysis](docs/experiments/COST_ANALYSIS.md) · [Failure Post-Mortems](docs/experiments/FAILURE_ANALYSIS.md) · [Pilot Validation](docs/experiments/PILOT_VALIDATION.md) · [ADR-001 DB](docs/decisions/001-database-selection.md) · [ADR-002 LLM](docs/decisions/002-llm-selection.md) · [ADR-003 Agents](docs/decisions/003-agent-architecture.md) |

---

## Contributing & Security

- Review [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.
- Report vulnerabilities privately per [SECURITY.md](SECURITY.md). Released under the [LICENSE](LICENSE).
