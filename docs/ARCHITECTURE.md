# System Architecture — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 01–12 & Reference A (Pages 15–16).*

---

## 1. Architectural Style

EnquiryOS uses a **modular monolith** paired with **decoupled asynchronous workers**:

- Core commercial logic, validation, deterministic pricing, hybrid RAG retrieval, workflow state machines, and governance rules live in shared domain services under `apps/api/`. Both HTTP handlers and asynchronous workers invoke the same validated service code.
- **Dual Runtime Support:** Runs seamlessly either as a **single-project serverless cloud deployment** (**Vercel Edge CDN + Python 3.12 Fluid Compute + Supabase PostgreSQL**) or as an **always-on multi-container Docker topology** (`infra/docker-compose.yml` separating stateless API replicas from `worker-default` and heavy `worker-media` Celery pools).

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    A["Channels: Web Chat SSE, Email, Voice, Images, WhatsApp"] --> B["FastAPI Application API (apps/api & api/index.py)"]
    B --> C["Auth, RBAC, Rate Limits & Tenant RLS Context"]
    C --> D["Enquiry, Ticket & Memory Services (4K Token Packer)"]
    C --> E["Transactional Outbox + Pilot Kill-Switch Gate"]
    E --> F["Celery Workers via Redis (default / media / dlq)"]
    F --> G["Shared Python Domain Services"]
    B --> G
    G --> H["LangGraph Coordinator & Tool Sandbox"]
    H --> I["Groq LLM Gateway (openai/gpt-oss-20b) + 10-Class Intent Router"]
    H --> J["Hybrid RAG Engine (pgvector HNSW + GIN BM25 + RRF + BGE Rerank)"]
    H --> K["Deterministic Commercial Tools (check_stock, get_rate, calculate_quote Decimal)"]
    D --> L["Supabase / PostgreSQL 17 + pgvector (RLS + Migrations 0001–0011)"]
    J --> L
    J --> M["Private S3-Compatible Object Storage (PDFs, Audio, Fabric Samples)"]
    H --> N["Observability (X-Correlation-ID, Prometheus /metrics, Audit Events, Eval Gates)"]
```

---

## 3. Request, Storage & Security Layers

1. **User Interface (`apps/web`):** React 19, TypeScript, Vite, Tailwind CSS, `shadcn/ui` serving 11 role-aware screens (`Overview`, `Inbox`, `Pipeline`, `Products & Quotes`, `Knowledge`, `Quality & Evals`, `Intent Routing`, `Scale & Recovery`, `Pilot & Ops`, `Admin & Audit`, `Enquiry Simulator`). Never stores LLM keys or external channel tokens.
2. **Application API (`apps/api` & `api/index.py`):** Validates payloads via Pydantic v2, binds `organisation_id` exclusively from verified session/token claims, applies `SET LOCAL app.current_organisation_id` for PostgreSQL RLS, enforces `expected_revision` optimistic locking (`409 Conflict`), and propagates `X-Correlation-ID` across every request, SSE stream, audit row, and worker job.
3. **Workers & Queue Isolation (`workers/`):** Celery + Redis separate latency-sensitive tasks (`default`: workflow steps, reminders, outbox sends) from resource-heavy parsing (`media`: `Docling` OCR, `faster-whisper` audio STT, `BAAI/bge-m3` embeddings), routing exhausted retries into `dlq` with persistent `job_executions` state recovery.
4. **AI Coordinator & Intent Routing (`workflow/`, `intent_routing/`):** LangGraph executes bounded tool pipelines (`check_stock`, `get_rate`, `calculate_quote`, `search_knowledge`) with PostgreSQL/Redis checkpoints so worker restarts never double-send quotes or re-create tickets. Small 10-class intent classifiers operate strictly in `route_only` mode with mandatory escalation on `complaint`, `refund`, and `unknown`.
5. **Storage & Hybrid Knowledge (`db/` + `knowledge/`):**
   - **PostgreSQL + `pgvector`:** Stores tenants, RBAC memberships, tickets, `field_history`, SKUs, stock snapshots, tier rates, versioned PDF quotes, snapshot approvals, document versions, HNSW embeddings, FTS indices, checkpoints, outbox records, eval runs, and pilot governance state across 11 migrations (`0001`–`0011`).
   - **Object Store:** Private tenant-prefixed S3/MinIO storage (`org/<organisation_id>/...`), with `/tmp/enquiryos_storage` automatically used in ephemeral serverless environments (`VERCEL=1`).
6. **Observability & Release Safety (`evals/`, `scalability/`, `pilot/`):** Exposes `GET /metrics` in Prometheus format alongside `infra/prometheus/alerts.yml`, enforces evaluation release gates & human sign-offs, and provides instant outbound send suspension (`POST /v1/pilot/kill-switch`), quote evidence tracing, verifiable erasure, and isolated backup-restore rehearsal.

---

## 4. Repository Layout

```text
EnquiryOS/
├── api/                  # Vercel Python 3.12 ASGI serverless entrypoint (api/index.py)
├── apps/
│   ├── web/              # React 19, TypeScript, Vite, shadcn/ui UI (11 workspaces)
│   └── api/              # FastAPI routers & 12 Python domain services
├── workers/              # Celery tasks (`default`, `media`, `dlq` queues)
├── db/                   # SQLAlchemy 2.x ORM models, session factories & Alembic 0001–0011
├── fixtures/             # Synthetic B2B textile products, tier rates & labelled buyer enquiries
├── evals/                # Versioned 100-case eval suite, 24-case dev split & 1,500 intent corpus
├── tests/
│   ├── unit/             # Pure deterministic pricing, deadline, budget & resilience tests
│   ├── integration/      # Multi-tenant PG RLS isolation, RBAC, RAG, workflows & pilot APIs
│   └── e2e/              # Modules 01–12 full end-to-end acceptance tests
├── infra/                # Multi-stage Dockerfiles, Compose stack, Prometheus alerts & HTTPS Nginx
├── docs/                 # Engineering contracts, module specs, ADRs, runbooks & benchmark logs
└── vercel.json           # Single-project Vercel Edge SPA + Python Fluid Compute configuration
```
