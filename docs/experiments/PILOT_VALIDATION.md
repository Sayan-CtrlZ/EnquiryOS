# Pilot Validation & Field Study Protocol — EnquiryOS

*Status: Pending External Field Sessions (`Target`: `3–5` textile suppliers, `>= 25%` median handling-time reduction)*
*Reference: `EnquiryOS_PRD.pdf`, Pages 14, 17.*

---

## 1. Measurement Discipline (`AGENTS.md` #6)

All previous benchmarks (`EVAL`, `M08`–`M11`) used **synthetic fixtures** and automated runners on workstation hardware. No textile supplier interview transcripts or external live-handling time reductions have been recorded yet and **none are fabricated here**.

---

## 2. Supplier Interview Protocol (`3–5` Businesses)

Before enabling limited approved sends in a live textile pilot, interview `3–5` supplier owners/sales leads walking through one recent buyer enquiry end-to-end:

1. **Pricing Authority & Rate Governance:** Who approves base tier rates vs. bespoke buyer discounts, and what fields (GSM, size breakdown, finish, Incoterm, deadline) strictly block issuing a quote?
2. **Follow-Up & Channel Rules:** Which channels carry real commitment (`email`, `WhatsApp`, voice notes), and after how many business days do reps manually follow up without spamming buyers?
3. **Missed Handoffs & Failure Modes:** Where do enquiries drop between initial intake, fabric sample verification, stock confirmation, and final quote approval?

| Supplier ID | Role Interviewed | Pricing Rules Confirmed | Follow-Up Cadence | Missed Handoffs Identified | Status |
|---|---|---|---|---|---|
| `SUP-01` .. `SUP-05` | Pending | Pending | Pending | Pending | **Pending Field Interviews** (`PLT-001`) |

---

## 3. Matched Handling-Time Comparison (`Manual` vs. `Prototype`)

| Metric | Manual Baseline (`N` cases) | Assisted Draft Mode (`N` cases) | Delta | Notes |
|---|---|---|---|---|
| Median Handling Time | Pending | Pending | Target `<= -25%` | Include human verification & edits |
| Incorrect Quote Rate | Pending | Pending | Target `0` increase | Verify `Decimal` rates, tiers & stock |
| Draft Rejection / Edit Reasons | Pending | Pending | — | Log per case in `pilot_issues` |

---

## 4. Reproducible Voice-Note-to-Quotation Demo Walkthrough

To record or rehearse the complete voice-note-to-quotation flow locally with deterministic fixtures (no paid credentials required):

1. Start API & web UI (see root [README.md](../../README.md)), log in as approver (`lead@enquiryos.local`), and open the **Inbox** tab.
2. Upload a `.wav` voice note (`500 black cotton T-shirts, 220 GSM, 200 M, 300 L, plain, Dubai before 15 January 2027`) + reference `.png` sample image (`POST /v1/attachments`).
3. Confirm uncertain transcript numbers if flagged (`PATCH /v1/tickets/{id}`), generate deterministic `Decimal` quote (`POST /v1/quotes` -> `USD 2,100.00`) + downloadable `fpdf2` PDF (`GET /v1/quotes/{id}/pdf`).
4. Approve the quote (`POST /v1/quotes/{id}/approve`) and verify outbox dispatch behavior with the pilot kill switch enabled (`manual_queue`), then inspect the complete line/rate/citation trace in **Pilot & Ops -> Explain Quote Lines & Evidence Citations**.
