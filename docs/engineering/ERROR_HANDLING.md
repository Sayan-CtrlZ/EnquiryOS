# Error Handling & Failure Recovery — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 01, 02, 05, 06, 08, 11.*

---

## 1. Philosophy

Failures in external AI providers, OCR/STT engines, storage, or outbound channels must **never** lose buyer data, corrupt financial state, or trigger duplicate outbound messages. When automated processing cannot proceed safely, degrade gracefully into an explicit human-review state with a clear reason.

---

## 2. Error Taxonomy

| Category | Examples | System Behavior |
|---|---|---|
| **Input / Validation Error (`400`/`422`)** | Missing required schema fields, invalid currency, invalid state transition | Reject immediately with structured field error and human-readable explanation; never mutate ticket state partially. |
| **Conflict / Stale State (`409`)** | Stale `expected_revision` on `PATCH`, approving a quote whose rate/ticket changed | Reject mutation, surface latest revision and diff, require re-review/re-approval. |
| **Authorization / Isolation (`401`/`403`/`404`)** | Disabled account, insufficient role, cross-tenant resource ID | Deny action, emit audit event, return `404` on foreign tenant IDs so existence is not leaked. |
| **Transient External Error (`429`/`503`/Timeout)** | LLM API timeout, rate limit, temporary S3/network glitch | Preserve original buyer payload; retry idempotent jobs up to `3` times with exponential backoff + jitter; fall back to manual entry (Module 01) or quarantine for staff review (Module 06+). |
| **Domain / Verification Ambiguity** | Size sum mismatch, missing policy citation, expired rate, low-confidence OCR/STT numbers | Flag specific issue (`needs_clarification` or `needs_review`); block automated quote approval/send. |
| **Uncertain Outbound Delivery** | Provider timeout after HTTP send call | Persist `unknown` delivery state in `outbox`; **reconcile with provider status before retrying** so zero duplicate external messages occur. |

---

## 3. Standardized API Error Shape

All `4xx`/`5xx` API responses use a consistent JSON structure (never exposing stack traces or secrets):

```json
{
  "error": {
    "code": "STALE_REVISION",
    "message": "Ticket revision 3 is outdated; current revision is 4.",
    "correlation_id": "req_01J...",
    "details": {
      "expected_revision": 3,
      "current_revision": 4
    }
  }
}
```

---

## 4. Resilience Rules by Component

- **LLM / Extraction Timeout:** Retain the raw incoming message and present an empty/editable manual-entry form to the rep. Record the failure and latency in run metrics.
- **Voice / OCR Failure:** Keep the ticket open in `needs_review` with the original audio/image/PDF accessible to authorized staff; flag uncertain numbers (`220` vs `200`, quantities, dates) explicitly.
- **Worker Crash Mid-Workflow:** LangGraph PostgreSQL checkpoints + durable `outbox` ensure restarting a worker resumes cleanly from the last committed checkpoint without repeating already-approved side effects.
- **Loop & Tool-Call Guardrails:** Cap tool calls per workflow run; repeated identical tool errors abort automated execution and route an explicit manual task to staff.
- **Exhausted Jobs:** Jobs failing after `3` transient retries move to a quarantined dead-letter state visible in Knowledge & Settings / Operations with owner recovery actions.
