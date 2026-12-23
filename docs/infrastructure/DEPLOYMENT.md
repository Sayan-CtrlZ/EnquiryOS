# Deployment Architecture — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 12 & Reference A (Pages 14–15).*

---

## 1. Container Topology

EnquiryOS deploys as separate stateless/scoped containers built from reproducible Dockerfiles in `infra/`:

1. **`web`:** Static/served React + TypeScript + Vite frontend (`apps/web`).
2. **`api`:** Stateless FastAPI replicas (`apps/api`) handling REST, auth/RBAC, SSE streaming, and durable event commits.
3. **`worker-default`:** Celery workers for lightweight workflow orchestration, outbox dispatch, and reminders.
4. **`worker-media`:** Dedicated Celery worker pool for CPU/GPU-heavy tasks (`Docling`, OCR, `faster-whisper`, embedding generation) so media parsing never starves API responsiveness.
5. **Managed / Stateful Backing Services:** PostgreSQL with `pgvector`, Redis, and private S3-compatible object storage.

---

## 2. Environment Promotion & Secrets

- Build immutable container images once and deploy the exact same image digest to **staging** and **production** with strictly separated environment secrets.
- Never bake `.env` files, provider API keys, or OAuth tokens into images.
- Serve all public/staff traffic behind TLS/HTTPS.

---

## 3. Operational Safety Checklist (Pre-Pilot)

- [x] Health checks configured on `web`, `api`, PostgreSQL, Redis, and Celery workers (`infra/docker-compose.yml` & `/health`)
- [x] Alerts active for queue backlog, delivery failures, and spend/quota anomalies ([infra/prometheus/alerts.yml](../../infra/prometheus/alerts.yml) & `/v1/pilot/readiness`)
- [x] Global & per-org `ENABLE_EXTERNAL_SENDS` + instant `PilotControl` kill switch verified (`POST /v1/pilot/kill-switch`)
- [x] Automated backup restoration rehearsed into an isolated staging environment with ticket/audit integrity verified (`bkp_a79e4baabc`)
- [ ] Controlled external pilot rollout: **Shadow Mode** (`active default`) → **Draft-Only** → **Limited Approved Sends** (pending `PLT-001` supplier field sessions)

---

## 4. Vercel + Supabase Cloud Hosting Guide (Recommended Live Demo & Pilot Setup)

EnquiryOS deploys cleanly as **one unified Vercel project** backed by **Supabase PostgreSQL + `pgvector`**:

### Architecture Overview
1. **Database Tier (`Supabase`):** Hosts managed PostgreSQL 17 + `pgvector` + Row-Level Security (`0011_module12_pilot` head). Keep using the Supabase Session/Transaction Pooler connection string (`aws-1-ap-south-1.pooler.supabase.com:5432` or `:6543`).
2. **Frontend + Backend (`Vercel` via root `vercel.json` + `api/index.py`):**
   - `apps/web` compiles via Vite into static assets (`apps/web/dist`) served on Vercel Edge CDN.
   - `api/index.py` runs FastAPI on Vercel Python 3.12 **Fluid Compute** (`maxDuration: 60s`), routing `/v1/(.*)`, `/health`, and `/metrics` on the **exact same origin** (`API_BASE_URL = ""` in production) so CORS and `HttpOnly` HTTPS session cookies work automatically.
   - Heavy optional ML packages (`faster-whisper`, `torch`, `transformers`, `peft`, `docling`) live outside core `[project].dependencies` so the Vercel Python bundle stays comfortably below Vercel's 500 MB standard Python limit.
   - When `VERCEL=1` is set in Vercel's runtime environment, `Settings` automatically enables `db_use_nullpool=True` (prevents Supabase pooler connection exhaustion across serverless instances), `session_cookie_secure=True`, and `/tmp/enquiryos_storage` for ephemeral runtime scratch files.
3. **Optional Dedicated Worker Pool (`worker-media` / Always-On Celery):** When enabling local `faster-whisper`, `Docling`, or persistent object storage outside Vercel ephemeral `/tmp`, attach an S3-compatible bucket (Supabase Storage / S3 / R2) and run `infra/Dockerfile.worker` (`-Q default` / `-Q media`) backed by Redis.

### Step-by-Step Vercel Setup
1. Import `Sayan-CtrlZ/EnquiryOS` in the **Vercel Dashboard** (Framework Preset: **Other**, Root Directory: `./` — root [vercel.json](../../vercel.json) supplies install/build/output/rewrites).
2. Add Environment Variables in Vercel **Project Settings → Environment Variables** (never commit `.env`):
   - `APP_ENV=production`
   - `DATABASE_URL=<your Supabase Pooler URI with URL-encoded password>`
   - `AUTH_SECRET_KEY=<random 32+ char hex secret>`
   - `MODEL_PROVIDER=groq` (or `mock` for zero-cost deterministic demo)
   - `GROQ_API_KEY=<optional Groq key if MODEL_PROVIDER=groq>`
   - `ENABLE_EXTERNAL_SENDS=false`
   - `STT_BACKEND=mock`
   - `RAG_BACKEND=deterministic`
   - `CELERY_TASK_ALWAYS_EAGER=true`
3. Deploy — run `alembic upgrade head` once from your workstation against Supabase (`already at 0011_module12_pilot (head)`). Live preview & production deploys update automatically on every push to `master`.
