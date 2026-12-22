# ADR 003: Single Stateful Workflow Before Multi-Agent Split

- **Status:** Accepted (Planned for Module 05 / Module 08)
- **Date:** 2026-12-22
- **Context:** Multi-agent architectures can distribute responsibilities across specialized prompts, but unmanaged agent swarms add latency, cost, duplicated state, and hard-to-debug failure modes.

---

## Decision

1. **Start with one stateful LangGraph workflow** in Module 05 coordinating validated steps (intake, classification, retrieval, deterministic tools, drafting, and human-in-the-loop approval pauses) with typed state and PostgreSQL checkpoints.
2. **Keep state mutations exclusively in the coordinator;** specialist nodes or tools return structured proposals, evidence IDs, or validation errors.
3. **Only introduce a separate verifier agent in Module 08 if an ablation study on the Module 09 test suite proves error reduction justifies the extra latency and cost.**

---

## Rationale

- Easier to trace end-to-end with one `correlation_id` and deterministic replay.
- Enforces bounded tool call budgets and clean human-review handoffs when tools fail or evidence is missing.
- Aligns directly with the PRD rule: *"Separate agents should only be introduced when they demonstrably improve quality or maintainability."*

---

## Consequences

- Workflow state schema must stay strictly typed and compact (`4,000`-token input budget in Module 08).
- Verification checks remain modular Python nodes so single-pass vs. two-pass verifier experiments can share the exact same tools and datasets.
