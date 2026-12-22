# Module 03 — Protect Each Business Workspace

*Status: Completed (Verified on Supabase PostgreSQL + RLS + Chrome E2E) | Prerequisite: Module 02 | Target Schedule: Week 2*
*Reference: `EnquiryOS_PRD.pdf`, Page 5.*

---

## Goal

Enforce multi-tenant boundaries, staff roles, permission checks, and audit logging **before** ingesting private company documents or connecting external channels.

---

## Core Requirements

1. **Roles & Permissions:**
   - **Sales Rep:** Read assigned tickets, edit extracted fields, request clarification, draft quotes, submit for review. Cannot approve outbound quotes.
   - **Approver:** View all org tickets, approve or reject specific quote revisions, authorize delivery. Edited quotes invalidate prior approval.
   - **Administrator:** Invite/disable staff, assign roles, manage integrations, products, retention, and policies. Approval requires an explicitly assigned extra permission.
   - **Worker:** Scoped service identity for single background jobs with narrow tools; zero access to raw credentials, arbitrary SQL, or unrestricted network.
2. **Defense-in-Depth Boundaries:**
   - Managed sign-in or hardened server sessions; derive `organisation_id` exclusively from verified membership.
   - Apply tenant filters and database row policies across tickets, files, search, caches, background jobs, and exports.
   - Re-verify permissions at tool execution time.
3. **Restricted Audit Trail:**
   - Log access changes, field edits, document publications, model actions, approvals, and delivery attempts with event IDs and redacted diffs.
   - Keep provider secrets and raw conversation contents out of routine logs.

---

## Acceptance Tests

1. **Cross-Tenant Isolation:** Seed two fictional suppliers (`Supplier A` and `Supplier B`) selling the exact same SKU at different rates. Logged in as `Supplier A`, attempt to open `Supplier B`'s ticket, download its file, retrieve its rates, and approve its draft. Every request must fail without disclosing `Supplier B`'s data.
2. **Mid-Session Account Revocation:** Disable an approver account while a draft is open. The next restricted action must fail immediately.
3. **Audit Reconstruction:** Verify a reviewer can reconstruct a quote approval decision from `audit_events` without exposing credentials.
