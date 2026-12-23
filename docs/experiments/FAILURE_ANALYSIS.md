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
