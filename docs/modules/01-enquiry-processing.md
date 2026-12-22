# Module 01 — From Message to Draft Quote

*Status: Completed (2026-12-22) | Prerequisite: None | Target Schedule: Week 1*
*Reference: `EnquiryOS_PRD.pdf`, Page 3.*

---

## Goal

Build a local prototype with one message input box, a small product CSV fixture, and a review panel so a single screen or command runs the full Page 1 textile quotation example deterministically.

---

## Build Sequence

1. **Test Fixture (`fixtures/`):**
   - Product CSV with columns: `sku`, `colour`, `material`, `gsm`, `size`, `available_units`, `unit_rate`, `currency`, `rate_version` (plus stock timestamp metadata).
   - `12` labelled enquiry messages covering complete, missing, and conflicting requirements.
2. **Extraction (`apps/api`):**
   - FastAPI + Pydantic v2 schema extraction via one live model adapter (`OpenAI` or `Gemini`) plus a deterministic `mock` fixture response for offline tests.
   - Return structured fields paired with evidence strings from the input message.
   - Validate quantities and units; keep unknown fields empty (`null`).
   - Pass explicit `reference_time` and `timezone` so relative deadlines resolve deterministically.
3. **Decision Logic:**
   - Require: `product`, `colour`, `material`, `gsm`, `quantities_by_size`, `printing_choice`, `destination`, and a dated `deadline`.
   - Verify sum of size quantities matches requested total (when a total is stated).
   - Generate one concise clarification question listing missing or conflicting fields.
4. **Deterministic Quote Calculation:**
   - Match CSV rows by product and variant attributes.
   - Compute line amounts and goods subtotal with `Decimal` arithmetic—never from LLM output.
   - Display line breakdown, explicit exclusions (freight, tax, delivery unconfirmed), and stock snapshot timestamp.
5. **Review Panel (`apps/web`):**
   - Show original message text (retained even on timeout), editable extracted fields, detected issues/warnings, draft quote, and next step.
   - Recalculate deterministically on manual field edits.
   - Keep **Send** button disabled.
   - Record elapsed time and model token usage per run.

---

## Acceptance Tests

1. **Complete Case:** Input `"200 M, 300 L, plain, before 15 January 2027"` (against 500 black cotton 220 GSM T-shirts, Dubai) with fixture stock `250 M` and `320 L` at `USD 4.20` → expect `USD 2,100.00` goods-only subtotal; freight, tax, and delivery marked unconfirmed.
2. **Missing Field Case:** Remove the size split → expect a concise clarification request.
3. **Total Conflict Case:** Change `L` quantity to `330` against total `500` → expect a total mismatch issue.
4. **Stock Warning Case:** Reduce available `L` stock to `280` → expect an explicit stock shortfall warning.
5. **Timeout Case:** Simulate model timeout → expect original message retained intact for manual field entry.
