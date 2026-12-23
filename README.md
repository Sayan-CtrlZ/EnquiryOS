# EnquiryOS

> An open-source, multimodal AI platform for business enquiry intake, knowledge-grounded responses, deterministic quotation drafting, and human-approved operations.

*Current status: Modules 01–12 complete and verified (`pilot/` rollout stage gates, instant external-send kill switch, DLQ recovery, quote evidence tracer, verifiable erasure, isolated backup restore verification, GitHub Actions CI/CD, Prometheus alerts, HTTPS reference config, Model Card, Pilot Runbook & `Pilot & Ops` UI; `scalability/` staged 1/10/50 load & 5-drill recovery suite; `intent_routing/` 10-class `1,500`-example dataset & benchmarks; `evals/` 100-case synthetic eval & safety gates; tiered Redis/PG memory & checkpoint recovery; multimodal intake across WebChat SSE/Gmail/Whisper/WhatsApp; PostgreSQL + `pgvector` hybrid RAG; tenant RBAC & RLS; LangGraph tool workflows & `fpdf2` quote PDFs; and snapshot-bound approvals/outbox).*

---

## Overview

Businesses—starting with **textile and apparel exporters**—receive customer enquiries across email, website chat, voice notes, images, PDFs, and messaging channels. Staff manually read unstructured requests, cross-check spreadsheets for stock and rates, draft quotations, and chase follow-ups.

**EnquiryOS** unifies incoming enquiries into one traceable workflow:

1. **Ingest & Understand:** Parse text, voice notes, reference images, PDFs, spreadsheets, and email threads into structured requirements with evidence spans.
2. **Identify Gaps & Clarify:** Detect missing or conflicting fields (e.g., missing size breakdown, ambiguous GSM, total mismatch) before quoting.
3. **Retrieve Grounded Knowledge:** Answer policy and catalogue questions using hybrid RAG (vector + BM25 + reranking) with exact document, page, or row citations.
4. **Calculate Deterministically:** Check live inventory and approved rate tables via validated backend services—never letting LLM-generated text decide prices or reserve stock.
5. **Approve & Deliver Safely:** Route quotations and sensitive actions through revision-bound human approval, idempotent outbox delivery, and full audit trails.
6. **Measure & Optimize:** Benchmark accuracy, latency, cost, and safety across hosted LLMs, RAG configurations, and fine-tuned smaller classifiers.

---

## Core Design Principles

- **One working flow at a time:** Build incrementally across 12 gated modules, keeping earlier acceptance tests green.
- **Deterministic commercial math:** Stock, currency, quantity tiers, discounts, and totals come strictly from database records and decimal arithmetic.
- **Multi-tenant isolation first:** Access control, row-level business boundaries, and worker tool scoping land before external channels or private documents.
- **Untrusted inputs by default:** Uploaded PDFs, emails, and buyer messages are treated as untrusted data and cannot override permissions or invoke unapproved tools.
- **Reproducible engineering:** Measure baselines, log failed experiments, separate synthetic benchmarks from pilot data, and never claim unverified targets as achieved metrics.

---

## Documentation Map

- **Product & Plan:** [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Design](docs/DESIGN.md) · [Tech Stack](docs/TECH_STACK.md) · [Roadmap](docs/ROADMAP.md) · [Progress](docs/PROGRESS.md)
- **Engineering:** [Database](docs/engineering/DATABASE.md) · [API](docs/engineering/API.md) · [Authentication](docs/engineering/AUTHENTICATION.md) · [Coding Standards](docs/engineering/CODING_STANDARDS.md) · [Error Handling](docs/engineering/ERROR_HANDLING.md) · [Security](docs/engineering/SECURITY.md)
- **AI Systems:** [LLM](docs/ai/LLM.md) · [RAG](docs/ai/RAG.md) · [Agents](docs/ai/AGENTS.md) · [Prompts](docs/ai/PROMPTS.md) · [Memory](docs/ai/MEMORY.md) · [Tool Calling](docs/ai/TOOL_CALLING.md) · [Evaluation](docs/ai/EVALUATION.md) · [Fine-Tuning](docs/ai/FINE_TUNING.md) · [Optimization](docs/ai/OPTIMIZATION.md)
- **Build Modules:** [01–12 Module Specs](docs/modules/01-enquiry-processing.md)
- **Infrastructure & Governance:** [Local Setup](docs/infrastructure/LOCAL_SETUP.md) · [Deployment](docs/infrastructure/DEPLOYMENT.md) · [Monitoring](docs/infrastructure/MONITORING.md) · [CI/CD](docs/infrastructure/CI_CD.md)
- **Decisions & Experiments:** [ADRs](docs/decisions/001-database-selection.md) · [Benchmarks](docs/experiments/BENCHMARKS.md) · [Model Comparison](docs/experiments/MODEL_COMPARISON.md) · [Cost Analysis](docs/experiments/COST_ANALYSIS.md) · [Failure Analysis](docs/experiments/FAILURE_ANALYSIS.md)

---

## Repository Layout

All application modules, migrations, evaluation datasets, deployment specs, and tests follow [Reference A](docs/ARCHITECTURE.md):

- `api/` — Vercel Python 3.12 ASGI serverless entrypoint (`api/index.py`)
- `apps/web` — React, TypeScript, Vite, shadcn/ui frontend
- `apps/api` — FastAPI application (`auth`, `enquiries`, `knowledge`, `workflow`, `quotes`, `integrations`, `workspace`, `memory`, `evals`, `intent_routing`, `scalability`, `pilot`)
- `workers` — Celery worker entry points (`default` and `media` queues)
- `db` — SQLAlchemy models and versioned Alembic migrations (`0001`–`0011`)
- `fixtures` — Synthetic products, rates, and labelled sample enquiries
- `evals` — Versioned evaluation datasets, runners, 10-class intent corpus, and benchmark reports
- `tests` — `unit/`, `integration/`, and `e2e/` automated test suites (`93` passing tests)
- `infra` — Dockerfiles, Docker Compose topology, Prometheus alert rules, HTTPS Nginx config
- `docs` — Architecture, engineering specs, modules, ADRs, runbooks, model card, and benchmark logs

---

## Quickstart (Local Demo, Docker & Vercel Cloud)

```powershell
# 1. Configure local environment (never commit .env; external sends disabled by default)
Copy-Item .env.example .env

# Option A — Local development (uv + npm)
uv sync --all-groups --extra ml-tuning
uv run alembic upgrade head
uv run uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000

# In a second terminal:
cd apps\web
npm install
npm run dev

# Option B — Reproducible Docker stack (Postgres + pgvector, Redis, MinIO, API, Workers, Web)
docker compose -f infra/docker-compose.yml up --build -d

# Option C — Single-project Vercel + Supabase Cloud Deploy (Frontend CDN + Python Fluid Compute)
# 1. Import Sayan-CtrlZ/EnquiryOS in Vercel (Root Directory: ./ — configured via vercel.json & api/index.py).
# 2. Set Vercel Env Vars: APP_ENV=production, DATABASE_URL=<Supabase Pooler URI>, AUTH_SECRET_KEY=<secret>,
#    MODEL_PROVIDER=mock (or groq + GROQ_API_KEY), ENABLE_EXTERNAL_SENDS=false, CELERY_TASK_ALWAYS_EAGER=true.
# 3. Supabase PostgreSQL is migrated via `uv run alembic upgrade head` (`0011_module12_pilot`).

# Seeded Demo Staff Accounts (synthetic local/dev fixture credentials only):
#   Admin:    admin@enquiryos.local / enquiryos-dev-pass
#   Approver: lead@enquiryos.local  / enquiryos-dev-pass
#   SalesRep: rep@enquiryos.local   / enquiryos-dev-pass

# 4. Run full verification checks
uv run ruff check api apps db workers tests
uv run mypy api apps db workers tests
uvx pyrefly check api apps db workers tests --python-interpreter-path .venv\Scripts\python.exe
uv run pytest
cd apps\web
npm run typecheck
npm run lint
npm run build
```

## Public Release Evidence

- **System Architecture & Containers:** [Architecture](docs/ARCHITECTURE.md) · [Docker Compose Stack](infra/docker-compose.yml) · [CI/CD Workflow](.github/workflows/ci-cd.yml)
- **Synthetic Example Datasets:** [Product Catalog CSV](fixtures/products.csv) · [Labelled Enquiries](fixtures/enquiries.json) · [100-Case Eval Suite](evals/suite_v1.json) · [1,500-Sample Intent Corpus](evals/intent_v1/)
- **Evaluation, Cost & Failure Reports:** [Benchmarks](docs/experiments/BENCHMARKS.md) · [Model Comparison](docs/experiments/MODEL_COMPARISON.md) · [Cost Analysis](docs/experiments/COST_ANALYSIS.md) · [Failure Post-Mortems](docs/experiments/FAILURE_ANALYSIS.md)
- **Pilot Governance & Model Card:** [Model & System Card](docs/ai/MODEL_CARD.md) · [Pilot Runbook & Limitations](docs/PILOT_RUNBOOK.md) · [Supplier Validation & Voice-to-Quote Demo Guide](docs/experiments/PILOT_VALIDATION.md)

---

## Contributing & Security

- Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before making changes.
- See [SECURITY.md](SECURITY.md) for vulnerability reporting and [LICENSE](LICENSE) for licensing terms.
