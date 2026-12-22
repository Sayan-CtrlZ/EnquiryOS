# Benchmarks — EnquiryOS

*Status: Pending — No benchmarks have been executed yet.*
*Reference: `EnquiryOS_PRD.pdf`, Modules 09, 11 & Reference C (Pages 11, 13, 17).*

---

## Reporting Standards

Every entry added to this file **must** report:
- Git commit SHA & configuration identifier
- Dataset version and fixture hash (synthetic vs. observed pilot separated strictly)
- Hardware environment (CPU/RAM/GPU) and provider mode (`mock` vs. live API)
- Exact test count (`N`), `p50` / `p95` / `p99` latency, error rate, and failed cases

---

## Proposed Target Gates (Unmeasured)

| Metric | Target | Current Status |
|---|---|---|
| Fixture Pricing Correctness | `0` incorrect totals | Not Measured |
| Tenant & Prompt Isolation | `0` leaks / unauthorized tool calls | Not Measured |
| Delivery Replay Idempotency | `0` duplicate tickets or sends | Not Measured |
| Retrieval `Recall@5` | `>= 90%` | Not Measured |
| Grounded Response Rate | `>= 95%` (abstention reported separately) | Not Measured |
| Intent Classification Macro-F1 | `>= 0.90` | Not Measured |
| Classification `p95` Latency | `< 500 ms` (warmed, incl. fallback) | Not Measured |

---

## Experiment Log

| Run ID | Date | Module | Hypothesis / Change | Dataset | Result Summary | Decision |
|---|---|---|---|---|---|---|
| *Pending* | — | M01 | Baseline offline & live extraction timing | 12-case fixture | Not run | — |
