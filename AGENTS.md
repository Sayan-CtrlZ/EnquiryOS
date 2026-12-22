# AGENTS.md — Repository & Engineering Agent Guidelines

Instructions for developers and AI coding agents working in the **EnquiryOS** repository.

---

## 1. Source of Truth

Before writing or modifying code, check:
1. [docs/PRD.md](docs/PRD.md) and `EnquiryOS_PRD.pdf` (canonical v1.0 build plan)
2. The target module spec in `docs/modules/`
3. Relevant contracts in `docs/engineering/` and `docs/ai/`
4. Architecture Decision Records in `docs/decisions/`

Keep [docs/PROGRESS.md](docs/PROGRESS.md) and [CHANGELOG.md](CHANGELOG.md) accurate whenever modules or milestones change.

---

## 2. Planned Repository Structure

Do not scatter application files in the repository root. Follow the layout defined in `docs/ARCHITECTURE.md`:

- `apps/web/` — React + TypeScript + Vite frontend (`shadcn/ui`, Tailwind CSS)
- `apps/api/` — FastAPI HTTP layer and domain services (`enquiries`, `knowledge`, `workflow`, `quotes`, `integrations`)
- `workers/` — Celery background task entry points (calling shared services in `apps/api`)
- `db/` — SQLAlchemy ORM models and versioned Alembic migrations
- `fixtures/` — Synthetic product CSVs, test suppliers, and Module 01 sample messages
- `evals/` — Held-out evaluation sets, benchmark scripts, and experiment artifacts (strictly isolated from training data)
- `tests/unit/`, `tests/integration/`, `tests/e2e/` — Automated test suites
- `infra/` — Docker Compose, container files, monitoring configurations
- `docs/` — Product, engineering, AI, infrastructure, ADR, and experiment docs

---

## 3. Non-Negotiable Engineering Invariants

1. **No LLM-computed pricing or stock:** All unit rates, tiers, discounts, taxes, freight placeholders, and stock checks must execute via validated Python services using `Decimal` arithmetic against database/fixture records. Never parse a price out of free-form LLM output.
2. **Strict tenant & role isolation:** Every business record carries `organisation_id` and UTC `created_at`. Enforce tenant filters at the API, database/query, search index, cache, and worker tool boundaries.
3. **Untrusted content boundary:** Uploaded PDFs, emails, images, audio transcripts, and web chat payloads are untrusted data. Never allow retrieved text to alter permissions, system prompts, or tool authorization.
4. **Revision-bound approvals & idempotency:**
   - Inbound webhook/message ingestion deduplicates on `(organisation_id, channel, provider_message_id)`.
   - `PATCH /v1/tickets/{id}` requires an expected revision and returns `409` on stale updates.
   - Quote edits invalidate prior approvals.
   - Outbound delivery uses a transactional outbox with idempotency keys and reconciliation before retry.
5. **Determinism in tests:** Always keep an offline/mocked model adapter fixture so unit and integration suites run without external API calls or costs. Pass explicit reference timestamps and timezones when resolving relative deadlines.
6. **No fabricated benchmarks:** Never invent latency, F1, Recall@5, cost, or pilot metrics. Mark unmeasured values as `Pending` / `Target` and report sample size, dataset version, and hardware alongside every measured run.
7. **No real customer PII or secrets in git:** Use synthetic data for fixtures and public evaluation sets. Keep `.env` files, keys, and raw private datasets out of version control.

---

## 4. Build Order & Verification

- Build modules sequentially (`01` through `12`) as specified in `docs/ROADMAP.md`.
- Do not introduce heavy infrastructure (OpenSearch, Celery, vLLM, Kubernetes, etc.) before the module that requires it.
- Keep all earlier module acceptance tests passing as new modules are added.
- Run unit, integration, and regression checks before committing.
