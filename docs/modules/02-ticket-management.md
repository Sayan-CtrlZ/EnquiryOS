# Module 02 — Keep One Record per Enquiry

*Status: Completed (Verified on Supabase PostgreSQL + Chrome E2E) | Prerequisite: Module 01 | Target Schedule: Week 2*
*Reference: `EnquiryOS_PRD.pdf`, Page 4.*

---

## Goal

Move from stateless single-message prototyping to persistent enquiries in PostgreSQL so a returning buyer can clarify or revise an order without restarting, and staff see history, ownership, and next actions.

---

## Core Requirements

1. **Persistence & Migrations (`db/`):**
   - Store products, variants, inventory snapshots, rate versions, tickets, messages, `field_history`, and quotes in PostgreSQL using SQLAlchemy 2.x and Alembic migrations.
   - Seed the Module 01 fixtures into the database (including an initial `organisation_id` so Module 03 multi-tenancy transitions cleanly).
   - Keep original incoming `messages` separate and immutable from latest confirmed ticket fields.
2. **Idempotent Message Identity:**
   - Enforce unique `(organisation_id, channel, provider_message_id)`.
   - Concurrent or repeated delivery of the same event returns the existing `ticket_id` and `job_id`.
3. **Safe Thread Matching:**
   - Match automatically only on exact reply or thread references.
   - Suggest possible cross-channel matches to reps for explicit confirmation—**never** auto-merge two enquiries solely on shared buyer name, phone, or product.
4. **Audit of Corrections (`field_history`):**
   - Record `old_value`, `new_value`, `author`, `timestamp`, and `evidence` for every field update.
   - Explicit later buyer corrections supersede earlier values; flag ambiguous edits.
   - Automatically invalidate existing quote drafts whenever underlying specs/quantities change.
5. **Ticket Lifecycle & Optimistic Locking:**
   - Stages: `New -> Clarifying`, `Ready -> In review`, `Approved -> Sent` (labelled delivery simulator until Module 06), `Closed / Reopened` (with `won`/`lost`/`withdrawn` + reason; new reply to closed ticket prompts rep to reopen or create new).
   - `PATCH /v1/tickets/{id}` enforces `expected_revision` and rejects stale writes with `409`.

---

## Acceptance Test

- Deliver one buyer message twice, restart the API process, then deliver a correction changing total quantity from `500` to `600`.
- Verify: **one** ticket exists, **both** distinct messages are stored, the correction (`500 -> 600`) is visible in `field_history`, any prior quote is invalidated, and the changed total requires a fresh size split before re-quoting.
