# Technology Stack — EnquiryOS

*Note: Technologies are adopted incrementally per module rather than installed all on Day 1.*

---

## Stack Matrix by Adoption Phase

| Layer | Technology | Introduced In | Purpose |
|---|---|---|---|
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2 | Module 01 | Typed HTTP API, validation, SSE streaming, shared domain services |
| **Frontend UI** | React, TypeScript, Vite, Tailwind CSS, shadcn/ui | Module 01 / 07 | Staff review UI, inbox, pipeline, quotes, and evaluation views |
| **LLM Gateway** | Groq SDK (`groq`) + Offline Mock (OpenAI/Gemini SDKs planned for comparisons) | Module 01 | Structured extraction, grounded drafting behind provider-agnostic interfaces |
| **Database & ORM** | PostgreSQL, SQLAlchemy 2.x, Alembic | Module 02 | Persistent enquiries, `field_history`, products, rates, quotes, audit logs |
| **Auth & Sessions** | Managed sign-in or secure server sessions + RBAC | Module 03 | Tenant membership verification and role enforcement |
| **Document Parsing** | Docling + OCR | Module 04 | Structure-aware PDF/text/CSV parsing preserving headings, pages, and tables |
| **Vector & Hybrid Search** | `pgvector`, BGE multilingual embeddings, BGE reranker, BM25 (Postgres FTS → optional OpenSearch) | Module 04 | Hybrid semantic + exact-code retrieval with RRF and reranking |
| **Object Storage** | S3-compatible storage (e.g., MinIO locally, S3 in cloud) | Module 04 / 06 | Private storage for uploaded PDFs, photos, and audio |
| **Agent Orchestration** | LangGraph | Module 05 / 08 | Stateful workflow graphs, conditional routing, checkpoints, HITL pauses |
| **Speech-to-Text** | Faster Whisper | Module 06 | Voice note and call transcription (English, Hindi, Hinglish) |
| **Queue & Cache** | Redis, Celery | Module 06 / 08 | Background jobs, short-lived run progress, embedding cache, outbox workers |
| **Observability** | Langfuse (or structured traces), Prometheus, Grafana | Module 07 / 09 / 11 | Token/cost tracing, latency percentiles, worker and queue metrics |
| **ML & Fine-Tuning** | scikit-learn (TF-IDF + LogReg), PyTorch, Hugging Face, PEFT (LoRA/QLoRA), vLLM (optional GPU) | Module 10 | Intent classifier baselines, compact encoder training, cost/latency study |
| **Testing & Evals** | Pytest, Playwright/E2E, RAGAS / custom eval harnesses | Module 01 / 09 | Unit, integration, tenant-isolation, replay, and retrieval/grounding checks |
| **Containers & CI/CD** | Docker, Docker Compose, GitHub Actions | Module 11 / 12 | Reproducible local stacks, CI gates, staging/production parity |
