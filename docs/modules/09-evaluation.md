# Module 09 — Make Quality Visible

*Status: Not Started | Prerequisite: Module 08 | Target Schedule: Week 7*
*Reference: `EnquiryOS_PRD.pdf`, Page 11 & Reference C (Page 17).*

---

## Goal

Expand the initial 12 fixture messages into a repeatable `100`-case evaluation suite and internal engineering dashboard that explains *why* any run failed and *what* changed between releases.

---

## Core Requirements

1. **100-Case Evaluation Dataset (`evals/`):**
   - Cover quotes, catalogue queries, policy questions, multi-turn corrections, escalations, incomplete requests, OCR errors, mixed languages (EN/HI/Hinglish), prompt injection text, and conflicting documents.
   - Label `intent`, `required_fields`, `valid_sources`, `expected_tool_calls`, and `prohibited_actions`.
   - Maintain a separate development tuning split grouped by customer, conversation, and template family.
   - Record dataset version, fixture hashes, and reviewer decisions (synthetic data only in public repo).
2. **Controlled Single-Variable Ablations:**
   - **Retrieval:** Vector-only vs. BM25-only vs. hybrid (RRF) vs. hybrid + reranker (`Recall@5`, citation accuracy, latency, missed SKU codes).
   - **Generation:** Direct prompting vs. grounded generation (human review for claim disputes; model judges alone cannot approve releases).
   - **Workflow:** Replay deterministic tool responses to verify question selection, exact quote totals, allowed transitions, escalation, duplicate handling, and approval gates.
3. **Operations Telemetry & Gating (`POST /v1/evals`, `GET /v1/evals/{id}`):**
   - Track `p50`/`p95` latency, time to first streamed event, per-stage timings, token counts, estimated spend, fallback rate, failed tools, and staff correction rates.
   - Link every failure to a redacted trace; persist results by commit SHA, model version, prompt version, and configuration.
   - Block deployment on any critical safety regression (pricing, isolation, or delivery).

---

## Acceptance Test

- Deliberately index an outdated policy document in a controlled evaluation run.
- Verify the evaluation report pinpoints the affected question, the outdated retrieved version, and the unsupported answer.
- Restore the active valid index, rerun the suite, and verify the regression clears.
