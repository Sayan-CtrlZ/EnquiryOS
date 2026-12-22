# ADR 002: LLM Gateway & Model Routing Strategy

- **Status:** Accepted
- **Date:** 2026-12-22
- **Context:** EnquiryOS needs structured extraction, grounded policy drafting, multimodal understanding, and 10-class intent classification while keeping tests deterministic, commercial pricing 100% accurate, and operational costs measurable.

---

## Decision

1. **Wrap all LLM calls behind narrow interfaces** (`extract`, `classify`, `embed`, `draft`) in a provider-agnostic model gateway.
2. **Include a mandatory offline `mock` adapter** from Module 01 for deterministic unit, integration, and CI tests.
3. **Implement one live hosted SDK adapter first** (Groq SDK implemented in Module 01; OpenAI/Gemini adapters remain cleanly pluggable for Module 09+ multi-provider comparisons).
4. **Never delegate pricing, stock, or approval math to any LLM.**
5. **Evaluate a smaller/fine-tuned intent classifier in Module 10** strictly on frozen held-out test metrics including fallback latency and cost.

---

## Rationale

- Prevents vendor lock-in and enables apples-to-apples A/B comparisons in `evals/`.
- Keeps unit and CI suites fast, free, and reproducible offline.
- Guarantees that if a fine-tuned small model loses net cost savings once fallback routing to a hosted LLM is counted, EnquiryOS retains the simpler baseline without sunk-cost bias.

---

## Consequences

- Requires disciplined schema/prompt versioning (`prompt_version`, `model_id`) on every run record.
- Extraction and drafting failures/timeouts must degrade gracefully to manual staff workflows rather than blocking ticket intake.
