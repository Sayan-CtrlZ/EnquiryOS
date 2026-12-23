# System Architecture — EnquiryOS

*Reference: System Boundaries & Records (`EnquiryOS_PRD.pdf`, Pages 15–16).*

---

## 1. Architectural Style

EnquiryOS uses a **modular monolith** with **separate background workers**:

- Business logic lives in shared Python service modules so both HTTP API handlers and asynchronous workers invoke the same validated rules.
- Infrastructure is introduced incrementally: Module 01 requires only FastAPI, one model adapter, and local fixtures; PostgreSQL, pgvector, S3-compatible storage, Redis/Celery, and OpenSearch enter only when their respective modules require them.

---

## 2. High-Level Flow

```mermaid
flowchart TD
    A["Channels: Web Chat, Email, Voice, Images, WhatsApp"] --> B["FastAPI Application API"]
    B --> C["Auth, RBAC & Tenant Context"]
    C --> D["Enquiry & Ticket Services"]
    C --> E["Durable Event Commit + Outbox"]
    E --> F["Celery Workers (Redis Broker)"]
    F --> G["Shared Python Services"]
    B --> G
    G --> H["LangGraph Workflow Orchestrator"]
    H --> I["Model Gateway (Hosted API / Small Classifier)"]
    H --> J["Hybrid RAG Engine (pgvector + BM25 + Reranker)"]
    H --> K["Validated Business Tools (Stock, Rates, Quotes)"]
    D --> L["PostgreSQL"]
    J --> L
    J --> M["Private S3 Storage (Media & PDFs)"]
    H --> N["Observability (Langfuse / Traces / Metrics)"]
```

---

## 3. Request & Processing Layers

1. **User Interface (`apps/web`):** React, TypeScript, Vite, Tailwind, shadcn/ui. Submits messages and staff decisions via FastAPI. Never holds provider credentials.
2. **Application API (`apps/api`):** Validates payloads with Pydantic, verifies staff membership and `organisation_id`, commits incoming events before dispatching background work, and streams live status via Server-Sent Events (SSE).
3. **Workers (`workers/`):** Celery + Redis execute parsing, OCR, transcription, embedding, workflow steps, and outbound delivery. Jobs receive record IDs rather than raw private payloads and recover undispatched tasks via a durable database outbox.
4. **AI Workflow (`workflow/`):** LangGraph coordinates intake, retrieval, tool requests, and human review pauses. Hosted OpenAI/Gemini SDKs (and later small local classifiers) sit behind clean `extract`, `embed`, `classify`, and `draft` interfaces.
5. **Storage (`db/` + Object Store):**
   - PostgreSQL stores identity, enquiries, `field_history`, products/variants/rates, documents/versions/chunks, `pgvector` embeddings, checkpoints, outbox, and audit logs.
   - Private S3-compatible storage holds uploaded PDFs, images, and audio recordings.
   - OpenSearch is optional for Module 04+ BM25 comparisons once PostgreSQL retrieval baselines work.
6. **Observability:** Correlation IDs link HTTP requests, Celery jobs, LangGraph checkpoints, Langfuse/structured traces, approvals, and Prometheus metrics.

---

## 4. Repository Layout

```text
enquiryos/
├── api/                  # Vercel Python 3.12 ASGI serverless entrypoint (api/index.py)
├── apps/
│   ├── web/              # React, TypeScript, Vite, shadcn/ui UI
│   └── api/              # FastAPI app & Python domain modules (enquiries, knowledge,
│                         #   workflow, quotes, integrations, intent_routing, scalability, pilot)
├── workers/              # Celery worker entry points (`default` & `media` queues)
├── db/                   # SQLAlchemy 2.x ORM models & Alembic migrations (0001–0011)
├── fixtures/             # Synthetic CSVs, sample enquiries, offline mock outputs
├── evals/                # Versioned evaluation datasets, 10-class intent corpus & reports
├── tests/
│   ├── unit/             # Pure deterministic calculations & schema validation
│   ├── integration/      # DB, RBAC, isolation, outbox, tool & pilot contracts
│   └── e2e/              # Modules 01–12 end-to-end buyer & pilot acceptance tests
├── infra/                # Dockerfiles, Docker Compose, Prometheus alerts & HTTPS proxy
├── docs/                 # Product, engineering, AI, modules, ADRs, runbooks & benchmarks
└── vercel.json           # Single-project Vercel SPA + Python Fluid Compute configuration
```
