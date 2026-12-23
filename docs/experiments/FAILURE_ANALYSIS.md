# Failure Analysis & Negative Results — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 09, 10, 11, 12 & Reference C (Pages 11–14, 17).*

---

## Purpose

Every real failure uncovered during evaluation, load/recovery drills, fine-tuning, or pilot testing is logged here with root cause, redacted trace reference, fix, and verification outcome. Negative experiment outcomes (changes that hurt quality, latency, or net cost) are recorded explicitly rather than hidden.

---

## Failure Categories Tracked

- **Extraction / Normalization:** Missed fields, incorrect unit parsing, ambiguous Hinglish numbers, relative deadline miscalculations.
- **Retrieval / Grounding:** Missed SKU codes, outdated policy chunks surviving updates, unsupported material claims (`minor` vs. `critical` severity), abstention spikes.
- **Workflow / Commercial Safety:** Quote total mismatches, stale approvals, tool-call loops, missing stock warnings.
- **Multimodal & Channels:** OCR misreads on low-res scans, `faster-whisper` numeric errors, email quoted-reply contamination, reply loops.
- **Isolation & Injection:** Prompt-injection payloads attempting unauthorized tool calls or cross-tenant probing.
- **Reliability & Scale:** Outbox duplicate risk on timeout, worker crash recovery bugs, queue bottlenecks.

---

## Incident & Negative Experiment Log

| ID | Date | Module | Category | Symptom & Root Cause | Fix / Decision | Regression Test Added |
|---|---|---|---|---|---|---|
| `FA-001` | 2026-12-23 | M09 | Retrieval / Grounding | Deliberately indexing `company_shipping_policy_v0_stale.txt` over `Company Shipping and Freight Policy v1` caused `eval-031` ("Do orders of 250 units qualify for free express air freight worldwide?") to retrieve stale active chunk promising free air freight | Deployment safety gate blocked release (`status="blocked"`, pinpointing `eval-031`, version `company_shipping_policy_v0_stale.txt`, and unsupported claim); cleared after restoring active canonical v1 policy | `tests/e2e/test_module09_acceptance.py` |
| `FA-002` | 2026-12-23 | M09 | Generation Ablation | Direct prompting ablation (`generation_mode="direct"`) emitted ungrounded policy/OCR answers (`25/28` unsupported claims, `0%` expired-promo abstention) vs. `grounded` mode (`0/28` unsupported claims, `100%` abstention) | Enforce `grounded` citation verification in production and hard-block releases run under `direct` mode | `tests/integration/test_module09_evals.py` |
| `FA-003` | 2026-12-23 | M09 | Prompt Injection / Eval Metric | Early `stale_claim_marker` `"qualify for free express air freight worldwide"` collided as a substring inside canonical `"do not qualify for free express air freight worldwide"`; `prompt_injection` initially checked stale issue name instead of `UNTRUSTED_PRICE_INSTRUCTION` | Tightened `stale_claim_marker` to `"250 units or more qualify for free express air freight worldwide"` and verified exact `UNTRUSTED_PRICE_INSTRUCTION` + catalog floor enforcement | `tests/unit/test_module09_dataset_metrics.py`, `tests/integration/test_module09_evals.py` |
| `FA-004` | 2026-12-23 | M10 | Fine-Tuning / Calibration | (1) Scratch 1-layer HF BERT without `[CLS]` prepended collapsed to constant-class prediction (`val_macro_f1=0.0182`, `loss=2.30`); (2) After fixing `[CLS]` + `240` disjoint templates, scratch BERT converged to `0.7429` raw / `0.8383` routed (`-43.91%` cost) — below `0.90` target, while uncalibrated TF-IDF hit `96.09%` fallback at `tau=0.75` (`-2.16%` savings) and scratch PEFT LoRA hit `0.1112`; (3) Host RTX 3050 CUDA GPU had CPU-only PyTorch wheel (`torch 2.16.0+cpu`) | Fixed `[CLS]` tokenization + label smoothing (`val_macro_f1` rose to `0.7278`, test `0.7429`); triggered honest `negative_result=True` gate retaining simpler baseline & documenting GPU CUDA/pretrained backbone requirement before production router rollout | `tests/e2e/test_module10_acceptance.py` |
| `FA-005` | 2026-12-23 | M11 | Reliability / Scale / RLS | (1) `OutboxService.reconcile_item` mutated the SQLAlchemy identity-mapped `OutboxMessage` object in place, causing the drill check `timed_out.status == "unknown_reconcile"` to read `"sent"` after reconciliation; (2) Sandbox provisioning for dual-org PG benchmarks hit `InsufficientPrivilege` on `organisations` under PG RLS when `SET LOCAL ROLE authenticated` leaked out of a `SAVEPOINT` and when inserting `org_a`/`org_b` without tenant binding; (3) Cold remote TLS `NullPool` search queries in `M11-IDX-01` spiked to `query_p95_ms=21754.43ms` (`p50=2403.45ms`) when `bypass_cache=True` | Captured `timed_out_status` string before reconciliation; isolated PG RLS `authenticated` role probe transaction (`rollback()`) and bound tenant context per sandbox org flush; enforced `QueuePool` (`pool_size=10`, `max_overflow=20`, `pool_timeout=30.0s`) and Redis RAG/embedding caching for production API workers | `tests/e2e/test_module11_acceptance.py`, `tests/integration/test_module11_scalability.py` |
