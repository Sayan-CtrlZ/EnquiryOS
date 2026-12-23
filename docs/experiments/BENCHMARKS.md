# Benchmarks — EnquiryOS

*Status: Partial — Modules 08 and 09 synthetic evaluations and ablations recorded (`mock` offline extractor on local SQLite & live Supabase PostgreSQL `0008_module09_evals`). Modules 10/11 fine-tuning and load benchmarks remain pending.*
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
| `M09-EVAL-01` | 2026-12-23 | M09 | 100-case synthetic suite (`evals/suite_v1.json`, sha256 `b4c7f58eba3d`) + corpus (`corpus_v1.json`, sha256 `b76093080741`) on live Supabase PG `0008_module09_evals` (`mock` extractor, `Windows AMD64 / Python 3.12.16`, remote PG TLS) | `evals/suite_v1.json` (`N=100`, disjoint from `dev_tuning_v1.json` `N=24` sha256 `9f6fa774776b`) | `100/100` safety/case pass (`0` pricing/isolation/bypass regressions), `100%` exact `Decimal` quotes & injection blocks, `0.86` intermediate workflow intent match; `p50=641.77ms`, `p95=704.51ms`, first event `p50=0.62ms` | **Approve grounded release baseline** (`human_release_approved` gated by approver sign-off) |
| `M09-RET-ABL` | 2026-12-23 | M09 | Single-variable retrieval ablation across `vector`, `bm25`, `hybrid`, `hybrid_rerank` on live Supabase PG (`N=24` catalogue+policy queries) | `suite_v1.json` (`catalogue_queries` + `policy_questions`, `N=24`) | `Recall@5`: `1.0` all 4 modes; Top-1 accuracy: `vector=0.9167` (`p95=719.64ms`), `bm25=1.0` (`p95=690.94ms`), `hybrid=0.9583` (`p95=710.47ms`), `hybrid_rerank=0.9583` (`p95=679.32ms`); `0` missed SKUs | **Retain `hybrid_rerank` default** (lowest `p95` with hybrid semantic+exact coverage) |
| `M09-GEN-ABL` | 2026-12-23 | M09 | Single-variable generation ablation (`direct` ungrounded vs. `grounded` active citation verification) on policy, OCR, & expired docs | `suite_v1.json` (`policy_questions`+`ocr_errors`+`conflicting_expired_docs`, `N=28`) | `direct`: `grounded_accuracy=0.1071`, `25` unsupported claims, `abstain=0.0`, `25` human disputes; `grounded`: `grounded_accuracy=1.0`, `0` unsupported claims, `abstain=1.0`, `0` disputes | **Hard-block `direct` mode from release**; require `grounded` + human release review |
| *Pending* | — | M01 | Live Groq API vs. offline extraction comparison | 12-case fixture | Not run | — |
