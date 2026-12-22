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
| *None yet* | — | — | — | Project initialized; implementation starts in Module 01 | — | — |
