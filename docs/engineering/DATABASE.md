# Database Architecture — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 02–05 & Reference B (Page 16).*

---

## 1. Core Principles

1. **Multi-tenancy from the start:** Every business table carries `organisation_id` (foreign key to `organisations.id`) and UTC `created_at`. Even in Module 02 (before full auth in Module 03), seed a default organisation so later migrations require no `NOT NULL` backfills.
2. **UTC events + buyer-local context:** Store all system timestamps in UTC (`TIMESTAMPTZ`), while preserving buyer-local date strings and recording the `timezone` used to resolve relative deadlines (e.g., `Asia/Dubai`).
3. **Immutability of raw sources & approved records:**
   - Never overwrite original buyer messages or approved knowledge versions in place.
   - Store monetary amounts as fixed-precision `NUMERIC` / `DECIMAL` paired with ISO currency codes—never IEEE floats.
4. **Versioned schema changes:** Manage all DDL via SQLAlchemy 2.x models and Alembic migrations in `db/`.

---

## 2. Minimum Persistent Record Groups

### Identity & Access
- `organisations` — Business workspace, default timezone, working calendar, active config rules (required fields, approval thresholds, reminder intervals).
- `users` — Staff accounts (`is_active`, credentials/managed auth subject).
- `memberships` — Links `users` to `organisations` with roles (`sales_rep`, `approver`, `admin`) and explicit granular permissions (e.g., `can_approve_quotes`).
- `customers` — Buyer records per `organisation_id` with verified channel identities kept strictly separate from suggested cross-channel matches. External IDs are scoped to `(organisation_id, channel, external_id)`.

### Enquiries & History
- `tickets` — `id`, `organisation_id`, `owner_id`, `stage` (`new`, `clarifying`, `ready`, `in_review`, `approved`, `sent`, `closed`), `intent`, `next_action`, `due_date`, `revision` (optimistic locking integer), `closed_reason`, `created_at`, `updated_at`.
- `messages` — `id`, `organisation_id`, `ticket_id`, `channel`, `provider_message_id`, `thread_ref`, `direction`, `raw_text`, `content_ref`, `timezone`, `created_at`. Unique constraint on `(organisation_id, channel, provider_message_id)`.
- `field_history` — `id`, `organisation_id`, `ticket_id`, `field_name`, `old_value`, `new_value`, `source_message_id`, `evidence_span`, `author_type`, `author_id`, `confirmation_status`, `created_at`.

### Commercial & Quoting
- `products` & `variants` — `sku`, `colour`, `material`, `gsm`, `size`, `organisation_id`.
- `inventory_snapshots` — `variant_id`, `organisation_id`, `available_units`, `warehouse`, `checked_at`. Lookups read stock without reserving it.
- `rate_versions` — `id`, `organisation_id`, `variant_id`, `min_qty`, `max_qty`, `unit_rate` (`NUMERIC`), `currency`, `effective_from`, `effective_to`, `is_approved`, `version_number`.
- `quotes` & `quote_lines` — `ticket_id`, `ticket_revision`, `quote_revision`, `status`, `goods_subtotal`, `discount_total`, `freight_status`, `tax_status`, `currency`, `pdf_object_key`, `is_valid`.
- `approvals` — `quote_id`, `quote_revision`, `approved_by`, `decision` (`approved`/`rejected`), `reason`, `snapshot_hash`, `recipient`, `attachments_hash`, `created_at`.

### Knowledge & Attachments
- `documents`, `document_versions` — Ownership, access scope, `effective_from`, `effective_to`, `status` (`queued`/`processing`/`ready`/`failed`), `is_active`, `version_number`.
- `chunks` & `embeddings` — `section_id`, `version_id`, `organisation_id`, `content`, `content_hash`, `page_number`, `row_reference`, `embedding` (`pgvector`), `embedding_model`, `embedding_dim`.
- `attachments` — Media/PDF metadata pointing to private S3 object keys, checksums, OCR/transcription status, and sample metadata (`sample_id`, `location`, `staff_notes`).

### Execution, Outbox & Audit
- `workflow_runs`, `tool_calls`, `checkpoints` — Correlation ID, typed state snapshots, latency, token usage, retry counts, error categories, checkpoint phase, and resume provenance.
- `outbox` — Transactional delivery/job dispatch queue with `idempotency_key`, `recipient`, `channel`, `status`, `provider_response`, `attempts`, and reconciliation timestamps.
- `reminders` — Scheduled follow-up jobs tied to `ticket_id`, business calendar due time, and auto-cancel state.
- `customer_preferences`, `conversation_summaries` — Verified buyer preferences and bounded rolling ticket summaries under 4,000-token context limits.
- `audit_events` — Restricted append-only log of access changes, field edits, document publications, model actions, approvals, and delivery attempts (redacted diffs; no secrets or raw conversation dumps).
- `eval_runs`, `eval_human_reviews` — Dataset version/hashes, commit SHA, configuration, aggregate scores, redacted failures, and human release sign-offs.
- `intent_experiment_runs`, `intent_routing_logs` — Intent classification benchmarks, frozen thresholds, fallback rates, and `route_only` inference logs.
- `job_executions`, `scalability_runs` — Persistent async job states (`pending`/`running`/`retrying`/`completed`/`failed`), DLQ failure reasons, staged `1/10/50` load results, optimization A/B, and recovery drill evidence.
- `pilot_controls`, `pilot_issues`, `backup_restore_drills` — Rollout stage (`shadow`/`draft_only`/`limited_approved_sends`/`manual_revert`), instant kill-switch state, retention/provider governance, named-owner pilot issues, and verified restore rehearsals.

All tenant tables enforce PostgreSQL Row-Level Security (`app.current_organisation_id`) via `0002` through `0011` Alembic migrations. Serverless runtimes (Vercel Functions with `VERCEL=1` / `DB_USE_NULLPOOL=true`) connect through the Supabase pooler using `NullPool`, while persistent API/worker containers use `QueuePool` (`pool_size=10`, `max_overflow=20`, `pool_timeout=30.0`).
