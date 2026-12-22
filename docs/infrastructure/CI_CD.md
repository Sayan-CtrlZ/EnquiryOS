# CI/CD Pipeline — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 12 & Reference C (Pages 14, 17).*

---

## 1. Continuous Integration Gates (GitHub Actions)

Every pull request and `main` branch push will run staged checks as modules are introduced:

1. **Static Checks:**
   - Python formatting & linting (`ruff`) + type checking (`mypy`/`pyright`)
   - Frontend TypeScript type check (`tsc --noEmit`), lint, and Vite production build
   - Secret/credential scan (prevent `.env` or key leaks)
2. **Database & Unit Suite (`tests/unit/`):**
   - Alembic migration upgrade/downgrade smoke check (Module 02+)
   - Deterministic decimal pricing, size validation, deadline parsing, and offline mock extraction tests
3. **Integration & Isolation Suite (`tests/integration/`):**
   - Idempotent message ingestion and `409` optimistic locking checks (Module 02+)
   - Multi-tenant isolation (`Supplier A` vs `Supplier B`) and prompt-injection safety checks (Module 03–04+)
   - Stale quote approval invalidation and outbox replay checks (Module 05–06+)
4. **Evaluation Smoke Suite (`evals/`, Module 09+):**
   - Fast deterministic workflow/RAG regression check using versioned fixtures; **critical safety regressions block merge/deployment**.

---

## 2. Continuous Delivery Rules

- Build and push tagged `web`, `api`, and `worker` container images from verified commits.
- Deploy identical image tags to staging first, run migration and health-check verification, then promote to production/pilot with explicit approval.
- Maintain tested rollback procedures to revert container tags and safely handle schema compatibility.
