# Module 12 — Deploy a Controlled Pilot

*Status: Not Started | Prerequisite: Module 11 | Target Schedule: Week 10*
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
