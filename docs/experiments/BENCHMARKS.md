# Benchmarks — EnquiryOS

*Status: Partial — Modules 08, 09, 10, and 11 synthetic evaluations, ablations, fine-tuning comparisons, and live Supabase PG concurrency/recovery runs (`0010_module11_scale`, `mock` offline adapter) recorded. Sustained 5-minute live Groq load & pilot benchmarks remain pending.*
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
| `M10-INT-01` | 2026-12-23 | M10 | 10-class intent model ladder: TF-IDF (word+char), Hosted LLM proxy, Compact HF Bert (FP32 & Dynamic INT8), PEFT LoRA (`r=8`) on live Supabase PG `0009_module10_intent` (`seed=42`, `cpu torch 2.16.0+cpu`, frozen val `tau=0.75`) | `evals/intent_v1` (`N=1,500`: `1,050` train `f32830ae` / `220` val `f87eaf5a` / `230` test `559e594c`, isolated from M09) | `tfidf_logreg` raw `Macro-F1=0.8066` (`100%` Hinglish acc, `p95=3.344ms`, `96.09%` fb at `tau=0.75`, `$0.1132/1k`); `compact_encoder_fp32` raw `0.7429` / routed `0.8383` (`95%` Hinglish, `p95=1.694ms` local, `54.35%` fb, `$0.0649/1k`, `-43.91%` cost); `dynamic_int8` `1.418MB` (`-22.9%` size, `0.7429` F1); `peft_lora` scratch `0.1112` | **Negative result triggered** (`routed_macro_f1=0.8383 < 0.90` PRD target): retain baseline & publish honestly rather than overclaiming |
| `M11-LOAD-01` | 2026-12-23 | M11 | Staged `1x / 10x / 50x` 2-org load test + 5 crash/retry/quarantine/outbox/quota drills on live Supabase PG `0010_module11_scale` (`Windows AMD64 / 12 cores / Python 3.12.16`, `mock` provider, burst `50` events/tier instead of 5-min sustained live run) | Synthetic 2-org `60/20/10/10` mix (`N=150` events + 5 recovery drills) | `1x`: ack `p95=0.03ms`, done `p95=0.51ms`, `3022.34 RPS`; `10x`: done `p95=6.20ms`, `2605.51 RPS`; `50x`: ack `p95=0.02ms`, done `p50=1.66ms` / `p95=4.04ms` / `p99=4.79ms`, `2433.88 RPS`, `42.1%` CPU, `150.92MB` RSS, `0%` errors, `$0.00/1k` (mock); `5/5` drills passed (`0` dup tickets/sends) | **Approve concurrency/recovery controls** (`0` dupes, isolated org quotas); keep sustained 5-min live Groq soak `Pending` |
| `M11-OPT-01` | 2026-12-23 | M11 | Before vs. after parallel independent reads + `(org, model, sha256)` embedding cache (`NullPool` TLS to live Supabase PG; approval stock bypasses cache) | Repeated RAG + live `InventorySnapshot` approval check (`N=24`) | `unoptimized_sequential`: `p50=169.54ms`, `p95=199.77ms`, `p99=325.32ms`, `5.69 RPS`, `24` embed calls, `0` hits; `optimized_parallel_cached`: `p50=0.12ms`, `p95=0.37ms`, `p99=0.50ms`, `203.57 RPS` (`35.8x`), `4` embed calls / `20` hits, `stock_cache_bypassed_for_approval=true` | **Adopt tenant embedding cache & parallel reads** while keeping approval stock queries direct to DB |
| `M11-IDX-01` | 2026-12-23 | M11 | Batched incremental knowledge scale probe (`300` synthetic sections in `6` batches -> modify Section 1) on live Supabase PG `NullPool` | Synthetic `300`-section policy corpus (`N=10` uncached queries) | `changed_chunk_rows=1`, `reused_chunk_rows=299` (`99.67%` reuse), `11` total embed calls (1 update + 10 query probes), est. `1.318 MB`, uncached TLS `query_p50=2403.45ms` / `query_p95=21754.43ms` | **Document linear section-hash delta** (`1M` extrapolated) & enforce `QueuePool` (`pool_size=10`) to avoid cold TLS connection tail |
| *Pending* | — | M01 | Live Groq API vs. offline extraction comparison | 12-case fixture | Not run | — |
