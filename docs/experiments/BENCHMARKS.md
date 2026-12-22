# Benchmarks — EnquiryOS

*Status: Partial — Module 08 coordinator-vs-verifier and 50-message budget experiments recorded (`mock` offline provider). Modules 09/10/11 full suites remain pending.*
*Reference: `EnquiryOS_PRD.pdf`, Modules 08, 09, 11 & Reference C (Pages 10, 11, 13, 17).*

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
| `M08-VER-01` | 2026-12-22 | M08 | Single-coordinator workflow vs. coordinator + separate verifier (`mock` offline adapter, `Windows-11-10.0.26300-SP0`, 12 cores) | `fixtures/enquiries.json` (`N=12`) | `single_workflow`: `12/12` decisions accurate (`0` material errors), `1,774` total tokens, `0.684 ms` avg; `coordinator_plus_verifier`: `12/12` (`0` errors), `4,256` total tokens (`+139.9%` token overhead), `0.715 ms` avg | **Retain single workflow** (server validation already prevents pricing/stock/conflict errors without extra verifier tokens) |
| `M08-BUD-01` | 2026-12-22 | M08 | 4k-token budget packer + rolling summary + irrelevant-doc filter vs. full raw history (`mock` provider on live Supabase PG `0007_module08_memory`) | Synthetic `50`-message thread (`500 -> 600` correction) + 1 unrelated cafeteria PDF/TXT | Packed `1,252` input tokens (`<= 4,000` cap) vs. `3,332` full-history tokens (`62.42%` reduction), `100%` critical constraints preserved (`qty=600`), `0` duplicate sends across crash/recovery | **Adopt 4k budget packer & PG checkpoints** |
| *Pending* | — | M01 | Live Groq API vs. offline extraction comparison | 12-case fixture | Not run | — |
