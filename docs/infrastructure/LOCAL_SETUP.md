# Local Development Setup — EnquiryOS

*Status: All 12 modules implemented (`api/`, `apps/api`, `apps/web`, `workers/`, `db/`, `fixtures/`, `evals/`, `infra/`, `tests/`).*

---

## 1. Prerequisites (By Module Phase)

### Phase A — Module 01 (Minimal Local Prototype)
- **Python 3.12+** via `uv`
- **Node.js 20+ / npm** (for `apps/web`)
- Optional: `GROQ_API_KEY` for live extraction (`MODEL_PROVIDER=mock` works completely offline with zero external keys)

### Phase B — Modules 02–05 (Persistence, RAG, Workflows)
- **PostgreSQL** (external Neon/Supabase `DATABASE_URL` in `.env`, or local Docker Postgres + `pgvector` for Module 04+). Standard `postgresql://...` or `postgres://...` URLs are automatically normalized to `postgresql+psycopg://...`.
- Run Alembic migrations before using `/v1/messages`, `/v1/tickets`, and `/v1/quotes`:
  ```powershell
  uv run alembic upgrade head
  ```
- **Docling / BGE models** (downloaded locally or run inside worker containers when Module 04 starts)

### Phase C — Modules 06–11 (Multimodal, Workers, Observability)
- **Redis + Celery** worker processes
- **Faster Whisper** (`cpu` or CUDA GPU) for voice transcription in Module 06
- Optional **Langfuse**, **Prometheus**, **Grafana**, and **OpenSearch** profiles in `infra/docker-compose.yml`

---

## 2. Environment Setup

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Keep `MODEL_PROVIDER=mock` and `ENABLE_EXTERNAL_SENDS=false` for safe offline testing, or set `MODEL_PROVIDER=groq` and `GROQ_API_KEY` for live extraction.
3. Never commit `.env` or private test data to version control.

---

## 3. Running & Verifying Full Stack (Modules 01–12)

### Backend (`apps/api`)
```powershell
uv sync --all-groups --extra ml-tuning
uv run alembic upgrade head
uv run uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend (`apps/web`)
```powershell
cd apps\web
npm install
npm run dev
```

### Quality & Acceptance Tests
```powershell
# Backend lint, strict type checks, and full 93-test suite
uv run ruff check api apps db workers tests
uv run mypy api apps db workers tests
uvx pyrefly check api apps db workers tests --python-interpreter-path .venv\Scripts\python.exe
uv run pytest

# Frontend typecheck, lint, and production build
cd apps\web
npm run typecheck
npm run lint
npm run build
```
