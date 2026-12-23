# CI/CD Pipeline — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 12 & Reference C (Pages 14, 17).*

---

## 1. Continuous Integration Gates (GitHub Actions)

Implemented in [.github/workflows/ci-cd.yml](../../.github/workflows/ci-cd.yml) on every pull request and push to `main` / `master`:

1. **Gate 1 — Static Checks, Build & Secret Hygiene:**
   - Secret scan rejecting tracked `.env` files, `gsk_`/`sk-` tokens, or hardcoded database credentials
   - Python linting (`ruff`) and strict type verification (`mypy --strict`, `pyrefly`)
   - Frontend TypeScript check (`tsc --noEmit`), ESLint, and Vite production bundle build
2. **Gate 2 — Database Migrations & Unit Suite:**
   - Alembic migration `upgrade head` → `downgrade -1` → `upgrade head` smoke verification against live PostgreSQL + `pgvector`
   - Unit test suite (`tests/unit/`): decimal arithmetic, deadline parsing, 4K context budgeting, and queue resilience
3. **Gate 3 — Integration, Multi-Tenant Isolation & E2E Acceptance:**
   - PostgreSQL RLS tenant isolation, RBAC enforcement, `409` optimistic locking, stale approval invalidation, transactional outbox replay, and Modules `01`–`12` acceptance tests (`tests/integration/` & `tests/e2e/`)
4. **Gate 4 — Evaluation Regression Smoke & Immutable Delivery:**
   - Fast deterministic eval gate checking pricing, isolation, and citation grounding invariants prior to immutable SHA-tagged container image packaging and Vercel production deployment.

---

## 2. Continuous Delivery Rules

- Vercel Git integration automatically builds and deploys `apps/web` + `api/index.py` on `master` pushes once checks succeed, while GitHub Actions validates SHA-tagged Docker image builds (`infra/Dockerfile.api`, `infra/Dockerfile.worker`, `infra/Dockerfile.web`).
- Staging promotion enforces Alembic schema verification and `/health` readiness checks; production operates behind an explicit `PilotControl` rollout stage (`shadow` default) and instant kill switch.
