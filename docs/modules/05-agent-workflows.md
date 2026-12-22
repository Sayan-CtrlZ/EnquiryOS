# Module 05 — Run Tools and Approve Quotes

*Status: Completed | Prerequisite: Module 04 | Target Schedule: Week 4*
*Reference: `EnquiryOS_PRD.pdf`, Page 7.*

---

## Goal

Replace the Module 01 local quotation fixture workflow with a controlled **LangGraph** orchestration pipeline backed by server-validated tools, versioned PDF drafts, and revision-bound approval gates.

---

## Core Requirements

1. **Workflow & Validated Tool Contracts:**
   - **Intake:** Validate message, extract fields, classify intent; route policy questions to retrieval, quotes to product matching, and complaints to staff; persist decision + evidence.
   - **`check_stock(sku, size_quantities)`:** Read-only lookup returning available units, warehouse, and checked timestamp. Never reserves stock; displays shortfalls and lets reps propose alternatives.
   - **`get_rate(...)`:** Returns approved rate, currency, quantity tier, and expiry. Rejects ambiguous matches, missing tiers, and mixed currencies. Discounts require authorized rules.
   - **`calculate_quote(...)`:** Decimal line math separating goods, approved discounts, freight, and taxes; unknown charges marked `pending`; never promises unverified delivery dates.
2. **LangGraph Coordination & Guardrails:**
   - Coordinate validated steps with durable human-review pauses.
   - Server validates every tool input, role permission, and business rule before execution.
   - Limit tool calls per run and return an explicit manual task when a tool fails.
3. **Versioned PDF & Approval Binding (`POST /v1/quotes`, `/approve`, `/send`):**
   - Generate a versioned PDF quote draft.
   - Bind approval strictly to `quote_revision`, `recipient`, `attachments`, `terms`, and `total`.
   - Recheck stock and rates before delivery; block changed, expired, or rejected drafts.
   - Record every attempted transition with actor and reason.

---

## Acceptance Tests

1. **Stale Approval Invalidation:** Approve the `USD 2,100.00` quote draft. Change the unit rate from `USD 4.20` to `USD 4.40` before sending. Verify the prior approval fails validation, the quote updates to `USD 2,200.00` goods subtotal, and fresh approval is required.
2. **Double-Click Idempotency:** Clicking **Approve** or **Send** twice must never create a second outbound delivery action.
