# Technology Stack — EnquiryOS

*Status: Production Architecture Implemented Across Modules 01–12 (Vercel Fluid Compute + Supabase PostgreSQL + Optional Containerized Media Workers).*

---

## Production Stack Matrix

| Layer | Implemented Technologies | Role in Production Architecture |
|---|---|---|
| **Frontend Workspace** | React `19`, TypeScript `5.8`, Vite `7`, Tailwind CSS `4`, `shadcn/ui`, Radix UI, `@fontsource-variable/geist`, `lucide-react` | 11 role-aware staff views, split-pane ticket & evidence inspectors, YouTube-style skeleton loading, scoped client cache, dark/light theme, mobile-responsive navbar |
| **Backend API & Docs** | Python `3.12+`, FastAPI `1.0.0`, Pydantic v2, Pydantic Settings, `uvicorn`, `fpdf2`, `python-multipart` | Strictly typed `/v1` API, `X-Correlation-ID` propagation, optimistic `409` concurrency, deterministic `Decimal` quoting engine, and downloadable PDF quote drafts |
| **LLM Gateway & Agents** | Groq Python SDK (`openai/gpt-oss-20b`), LangGraph `1.0+`, Custom 4,000-Token Budget Packer, Offline Fixture Adapter | Schema-validated intake extraction with exact message spans, stateful tool routing (`check_stock`, `get_rate`, `calculate_quote`, `search_knowledge`), checkpoint recovery, and offline deterministic CI verification |
| **Knowledge RAG & Media** | PostgreSQL `pgvector` (`HNSW` cosine), PostgreSQL GIN FTS (`rank-bm25`), `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, `Docling`, `pypdf`, `faster-whisper` (`small`/`int8`) | Incremental SHA-256 section-diff indexing, hybrid semantic + exact SKU retrieval with RRF & cross-encoder reranking, citation abstention gating, EN/HI/Hinglish STT, and physical fabric sample review gates |
| **ML Classification Ladder** | `scikit-learn` (TF-IDF + Logistic Regression), PyTorch, Hugging Face `Transformers`, `PEFT` (LoRA & Dynamic INT8 Quantization) | 10-class intent triage (`route_only`), validation-frozen confidence thresholds (`tau=0.75`), mandatory escalation for sensitive intents, and fallback-adjusted cost/latency benchmarking |
| **Database & Persistence** | Supabase / PostgreSQL `16–17`, SQLAlchemy `2.x`, Alembic (`0001`–`0011`), PostgreSQL Row-Level Security (`app.current_organisation_id`) | Multi-tenant isolation, `field_history`, rate/inventory snapshots, approvals, outbox, audit trails, eval runs, DLQ tracker, and pilot controls |
| **Queues, Cache & Storage** | Redis `7`, Celery `5.4+` (`default` / `media` / `dlq` queues), S3-Compatible Storage (`MinIO` / S3 / R2 / Vercel `/tmp` scratch) | Tenant `(organisation_id, model, sha256)` embedding cache, run progress telemetry, isolated heavy-media worker queues, and private attachment storage |
| **Cloud, Observability & CI** | Vercel Edge CDN + Python 3.12 Fluid Compute (`bom1`), Docker & Docker Compose, Nginx TLS, Prometheus `/metrics` & alert rules, GitHub Actions (`ruff`, `mypy`, `pyrefly`, `pytest`, Vite build) | Same-origin global edge + serverless execution, isolated container builds, per-org RPM/`429` backpressure, secret hygiene, and automated 4-gate CI/CD |

---

## Runtime Profiles

- **Cloud Serverless Profile (`Vercel + Supabase`):** Bundles core runtime packages (`< 500 MB`, measured `364.24 MB`), routes `/v1/*`, `/health`, and `/metrics` through [api/index.py](../api/index.py) with `DB_USE_NULLPOOL=true` over Supabase's IPv4 pooler, runs live Groq extraction, and operates safely in Shadow Mode (`ENABLE_EXTERNAL_SENDS=false`).
- **Full Worker Container Profile ([docker-compose.yml](../infra/docker-compose.yml)):** Installs optional `--extra rag-local` and `--extra media-local` dependencies (`Docling`, `sentence-transformers`, `faster-whisper`) inside `worker-media` alongside persistent `QueuePool` Postgres, Redis, and MinIO object storage.
