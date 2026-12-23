# Pilot Operations & Governance Runbook — EnquiryOS

*Version: v1.0 (Module 12)*
*Reference: `EnquiryOS_PRD.pdf`, Page 14 & [Security Architecture](engineering/SECURITY.md).*

---

## 1. Controlled Rollout Stages

Every new business workspace starts with **external sends disabled** (`rollout_stage = "shadow"`, `kill_switch_active = true`). Progression requires explicit pilot administrator approval:

1. **`shadow`:** Staff compare EnquiryOS structured intake and draft quotes alongside existing manual workflows. Outbound email/WhatsApp sends are held in `manual_queue`.
2. **`draft_only`:** Reps use Inbox, RAG, and deterministic PDF draft generation to prepare quotes faster; staff review and send externally through existing channels.
3. **`limited_approved_sends`:** Approvers selectively permit pre-checked deliveries for approved quotes (`kill_switch_active = false`, valid channel credentials configured).
4. **`manual_revert` (Emergency Halt):** Instant fallback restoring pure manual operations while preserving full audit & ticket continuity.

### Mandatory Instant Revert Triggers

Engage `/v1/pilot/kill-switch` (`POST /v1/pilot/revert-trigger`) immediately if any of the following occur:
- Any duplicate external message send (`duplicate_outbox_sends > 0`)
- Any cross-tenant data visibility or permission boundary anomaly
- Any verified quote rate, discount, currency, or total discrepancy

---

## 2. Agreed Pilot Data Retention & Approved Provider Flows

| Data Asset | Default Retention | Storage Boundary | Verifiable Purge (`POST /v1/pilot/erase`) |
|---|---|---|---|
| **Buyer Messages & Threads** | `365` days (`messages_days`) | PostgreSQL (org RLS) | Customer erasure purges tickets, messages, preferences & Redis keys |
| **Voice Notes & Media** | `90` days (`audio_days`) | Private S3 prefix (`org/<org_id>/attachments/...`) | Storage object unlinked & DB attachment record removed |
| **Knowledge Docs & Embeddings** | `365` days (`files_days`) | Private S3 + PostgreSQL `document_chunks` | Purges `Document`, `DocumentVersion`, `DocumentChunk` vectors, `RagAnswerCache`, storage file & Redis `emb_vec` cache |
| **Audit Logs** | `365` days (`logs_days`) | PostgreSQL `audit_events` (redacted diffs) | Preserved redacted without secrets or raw PII |
| **DB Snapshots / Backups** | `30` days (`backups_days`) | Isolated staging snapshot verification | Verified via SHA-256 checksum & row count checks |

### Approved Provider Data Flows
- **PostgreSQL + `pgvector`:** Stores structured business records, hashed credentials, and dense embeddings isolated per `organisation_id`.
- **Groq API (Optional Live Extractor):** Receives single scrubbed enquiry snippets when `MODEL_PROVIDER=groq`; never receives bulk customer exports or database credentials; `mock` runs remain 100% local.
- **Private S3-Compatible Object Storage (`MinIO` / S3):** Stores tenant-prefixed binaries under `org/<organisation_id>/` without public URLs; served exclusively via authenticated backend endpoints.

---

## 3. Operator Acceptance Procedures

### A. Disabling All Outbound Sends (Kill Switch)
- **UI:** Open **Pilot & Ops** tab -> enter reason -> click **Engage Instant Kill Switch & Revert Manual**.
- **API:** `POST /v1/pilot/kill-switch` (`{"reason": "...", "revert_to_manual": true}`).
- **Verification:** `GET /v1/channels/status` confirms `"external_sends_enabled": false`; any subsequent `POST /v1/quotes/{id}/send` holds the delivery cleanly in `manual_queue`.

### B. Recovering a Quarantined Failed Job
- Navigate to **Pilot & Ops -> Quarantined DLQ Jobs Awaiting Recovery** (or `GET /v1/scalability/jobs?status=failed`).
- Inspect the explicit `failure_reason`, resolve the upstream dependency (e.g., object store availability), and click **Recover Job** (`POST /v1/pilot/jobs/{job_id}/recover`).
- Confirm readiness alerts clear (`quarantined_dlq_jobs = 0`) and `pilot.dlq_job_recovered` appears in Audit Events.

### C. Explaining Quote Evidence & Citations
- Navigate to **Pilot & Ops -> Explain Quote Lines & Evidence Citations** (or `GET /v1/pilot/quotes/{quote_id}/trace`).
- Verify each `QuoteLine` (`sku`, `size`, `quantity`, `available_units`, `unit_rate`, `rate_version`), originating buyer `FieldHistory` evidence spans, `Approval` snapshot hash, `OutboxMessage` status, and workflow `ToolCall` trace.

### D. Rehearsing Isolated Backup Restoration
- Run **Rehearse Backup Restore** (`POST /v1/pilot/backup-restore-rehearsal`) to serialize org `Customer`, `Ticket`, `Message`, `Quote`, and `AuditEvent` records, restore them into an isolated SQLite staging database, and verify matching row counts and SHA-256 digest.
