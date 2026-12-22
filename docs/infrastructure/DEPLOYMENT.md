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

- [ ] Health checks configured on `web`, `api`, PostgreSQL, Redis, and Celery workers
- [ ] Alerts active for queue backlog, delivery failures, and daily AI spend anomalies
- [ ] Global & per-org `ENABLE_EXTERNAL_SENDS` kill switch verified
- [ ] Automated PostgreSQL + S3 backup restoration rehearsed into an isolated staging environment with ticket/audit integrity verified
- [ ] Controlled pilot rollout plan: **Shadow Mode** → **Draft-Only** → **Limited Approved Sends**
