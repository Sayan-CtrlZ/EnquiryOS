# Coding Standards — EnquiryOS

---

## 1. General Principles

- **Clarity over cleverness:** Write small, single-purpose functions with shallow nesting and explicit early returns.
- **Shared services over duplication:** Domain rules (pricing, validation, state transitions, search filtering) live in shared Python service modules called by both `apps/api` routes and `workers/` tasks.
- **Strict typing everywhere:**
  - Python: Full type annotations (`mypy` / `pyright` strict-friendly), Pydantic v2 models for I/O boundaries, `Decimal` for all currency/quantity calculations.
  - TypeScript: `strict: true`, zero `any` escape hatches without justification, generated or mirrored API DTO types.

---

## 2. Python (`apps/api`, `workers`, `db`, `evals`)

- **Formatting & linting:** `ruff` (lint + format) with deterministic import sorting.
- **Monetary & numeric rules:**
  - Never represent prices, discounts, tax rates, or subtotals as `float`. Always use `decimal.Decimal` with explicit currency quantization (e.g., `ROUND_HALF_UP` to 2 decimal places for USD/AED/INR line totals, documented per currency).
  - Validate units and quantities explicitly (positive integers for garment piece counts; positive numeric GSM).
- **Time & timezone handling:**
  - Always use timezone-aware `datetime` objects in UTC internally (`datetime.now(timezone.utc)` only at edge boundaries; pass `now` / `reference_time` explicitly into domain logic for deterministic testing).
- **Database access:**
  - Use SQLAlchemy 2.x typed queries; never interpolate untrusted text into raw SQL strings.
  - Require explicit `organisation_id` parameter on every tenant-scoped repository/service method.

---

## 3. TypeScript & React (`apps/web`)

- **Formatting & linting:** ESLint + Prettier + `tsc --noEmit`.
- **Component structure:** Keep UI components presentational and stateless where possible; isolate API client calls and SSE reconnection state into dedicated hooks/services.
- **Safety:** Never store API keys or secrets in frontend env vars or bundle code. Treat all buyer text, email HTML, and document excerpts as untrusted text (sanitize/escape properly—no raw `dangerouslySetInnerHTML` on buyer/document content).
- **Accessibility:** Keyboard navigation for inbox/pipeline queues, semantic buttons/labels, and status badges that pair color with clear text.

---

## 4. Testing Discipline

- `tests/unit/` — Pure logic (extraction normalization, missing-field checks, size-total mismatches, decimal pricing, state transition rules). Must run offline in milliseconds.
- `tests/integration/` — FastAPI routes, SQLAlchemy migrations, idempotency, `409` concurrency, RBAC, tenant isolation, RAG version replacement, outbox recovery.
- `tests/e2e/` — Full buyer-to-approval flows matching each module's acceptance test.
- Never delete or weaken an existing module's acceptance test to make a later change pass.
