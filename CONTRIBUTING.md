# Contributing to EnquiryOS

Thank you for contributing to **EnquiryOS**. This project is built iteratively across 12 acceptance-tested modules with strict emphasis on reliability, tenant isolation, deterministic pricing, and reproducible AI evaluations.

---

## Before You Start

1. Read [README.md](README.md), [AGENTS.md](AGENTS.md), and [docs/PRD.md](docs/PRD.md).
2. Review [docs/engineering/CODING_STANDARDS.md](docs/engineering/CODING_STANDARDS.md) and [docs/engineering/ERROR_HANDLING.md](docs/engineering/ERROR_HANDLING.md).
3. Check [docs/PROGRESS.md](docs/PROGRESS.md) and [docs/ROADMAP.md](docs/ROADMAP.md) to see the current active module.

---

## Development Workflow

1. **Branch from `main`** using descriptive branch names:
   - `feat/<module-or-scope>` (e.g., `feat/m01-quote-extraction`)
   - `fix/<issue-summary>`
   - `docs/<topic>`
   - `exp/<experiment-name>`
2. **Keep changes focused:** Prefer small, single-purpose PRs mapped to one module acceptance test, bug fix, or experiment.
3. **Never leak secrets or real customer data:**
   - All fixtures, evaluation sets, and screenshots must use **synthetic** or explicitly sanitized, permissioned data.
   - Never commit `.env` files, API tokens, or customer logs.
4. **Update tests and docs together:**
   - Every pricing rule, permission check, or API contract change must include tests (`tests/unit`, `tests/integration`, or `tests/e2e`).
   - Every new ADR goes in `docs/decisions/` and every benchmark change updates `docs/experiments/`.

---

## Testing Expectations

When opening a pull request, verify:

- [ ] Unit tests pass (`tests/unit/`, including offline deterministic model fixture tests)
- [ ] Integration tests pass (`tests/integration/`, including tenant isolation and idempotency checks once enabled)
- [ ] Earlier module acceptance tests remain green
- [ ] Linting and static type checks pass (Python and TypeScript)
- [ ] Any prompt, schema, or evaluation dataset edits include updated version identifiers and hashes

---

## Experiment Contributions

For RAG, prompt, or model fine-tuning PRs:
- Change **one variable at a time** against a recorded baseline.
- Document hypothesis, dataset version, hardware, failures, and decision in `docs/experiments/`.
- Negative results are valuable—document and submit them honestly rather than cherry-picking configurations.

---

## Reporting Issues & Security

- Use GitHub Issues for bugs, feature proposals, and benchmark discrepancies.
- For security vulnerabilities, **do not** open a public issue; follow [SECURITY.md](SECURITY.md).
