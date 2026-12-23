# Module 12 — Deploy a Controlled Pilot

*Status: Completed | Prerequisite: Module 11 | Target Schedule: Week 10*
*Reference: `EnquiryOS_PRD.pdf`, Page 14.*

---

## Goal

Package EnquiryOS into reproducible containers with CI/CD, operational safeguards, backups, and sanitized public release evidence—ready for a supervised single-business pilot (with real outbound sends disabled until staff readiness is verified).

---

## Core Requirements

1. **Deployment & CI/CD:**
   - Separate containers for `web`, `api`, and `worker`.
   - GitHub Actions runs migrations, unit tests, integration tests, and a fast evaluation smoke suite.
   - Promote identical container images from staging to production with isolated secrets.
2. **Operational Readiness:**
   - Serve behind HTTPS; configure health checks and alerts for queue backlog, delivery failures, and AI spend spikes.
   - Implement an instant kill switch to disable external sends.
   - Rehearse backup restoration into an isolated environment and verify full ticket/audit history.
3. **Data Governance & Controlled Rollout:**
   - Define retention windows for messages, audio, files, logs, and backups; document third-party provider data flows; verify deletion across DB rows, S3 objects, embeddings, and caches.
   - Rollout stages: **Shadow Mode** (compare vs. manual work) → **Draft-Only Assistance** → **Limited Approved Sends**. Immediately revert to manual handling on duplicate send, cross-tenant exposure, or incorrect pricing.
4. **Supplier Validation & Public Release Artifacts:**
   - Interview `3–5` textile suppliers (pricing authority, follow-up rules, missed handoffs) and measure matched manual vs. assisted handling time.
   - Publish sanitized demo, setup README, architecture diagram, synthetic example dataset, benchmark report, model card, limitations, one failure post-mortem, and a short voice-note-to-quotation video.

---

## Acceptance Test

- A fresh user can launch the demo cleanly from `README.md`.
- A pilot owner demonstrates disabling outbound sends, recovering a quarantined failed job, and tracing every line/citation of a quote.
- Log all unresolved pilot issues with named owners.

---

## Implemented Safeguards & Verification (`0011_module12_pilot`)

- **CI/CD & Production Hardening:** Added [ci-cd.yml](../../.github/workflows/ci-cd.yml) (4 gates: static/secret hygiene, Postgres migration upgrade/downgrade + unit/integration/eval smoke, immutable SHA container build, staging-to-production promotion), [alerts.yml](../../infra/prometheus/alerts.yml), and [nginx.https.conf](../../infra/nginx.https.conf).
- **Schema, Rollout Gates & Kill Switch:** Added `pilot_controls`, `pilot_issues`, and `backup_restore_drills` in [0011_module12_pilot.py](../../db/migrations/versions/0011_module12_pilot.py) with PostgreSQL RLS. Workspaces default to `rollout_stage="shadow"`, `kill_switch_active=True`, forcing live outbound channels into `manual_queue` in [OutboxService](../../apps/api/integrations/outbox.py) even if `ENABLE_EXTERNAL_SENDS=true`.
- **Operator Recovery, Tracing, Deletion & Backup Drills:** Implemented [PilotOperationsService](../../apps/api/pilot/service.py), [routes_pilot.py](../../apps/api/routes_pilot.py), and [PilotWorkspace.tsx](../../apps/web/src/components/PilotWorkspace.tsx) supporting instant kill switch & manual revert triggers, DLQ job recovery (`/v1/pilot/jobs/{job_id}/recover`), end-to-end quote line/rate/stock/citation tracing (`/v1/pilot/quotes/{quote_id}/trace`), verifiable deletion across DB/storage/vectors/caches (`/v1/pilot/erase`), and isolated backup restoration verified on live Supabase PG (`bkp_a79e4baabc`: `6` tickets, `10` messages, `6` quotes, `87` audit events, SHA-256 `9e626ada71ec`).
- **Release Evidence & Honest Pending Scope:** Published [MODEL_CARD.md](../ai/MODEL_CARD.md), [PILOT_RUNBOOK.md](../PILOT_RUNBOOK.md), [PILOT_VALIDATION.md](../experiments/PILOT_VALIDATION.md), and root [README.md](../../README.md). External `3–5` supplier interviews and a recorded live video remain tracked honestly as open item `PLT-001` (`Pilot Product Lead`).
