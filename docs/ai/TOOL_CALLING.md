# Tool Calling & Validation Contracts — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 03, 05 (Pages 5, 7).*

---

## 1. Core Principle

An AI model may **request** a tool call, but the **server** validates inputs, checks caller/tenant permissions, enforces business rules, executes deterministic Python services, and bounds execution.

---

## 2. Approved Business Tools

### `check_stock(organisation_id, sku, size_quantities)`
- **Purpose:** Verify current available units by SKU and requested size breakdown.
- **Behavior:** Returns `available_units` per variant/size, `warehouse`, `checked_at` timestamp, and explicit shortfalls.
- **Constraint:** Strictly read-only—**never reserves stock** and never uses stale cached inventory to approve a quote.

### `get_rate(organisation_id, sku, variant_attrs, quantity, as_of_time)`
- **Purpose:** Look up approved unit price from `rate_versions`.
- **Behavior:** Returns `unit_rate` (`Decimal`), `currency`, `quantity_tier`, `rate_version`, and `expiry`.
- **Rejection rules:** Reject ambiguous product/variant matches, missing quantity tiers, unapproved/expired rates, and mixed currencies across a quote. Discounts must reference explicit authorized discount rules.

### `calculate_quote(organisation_id, line_items, approved_discounts, freight_input, tax_input)`
- **Purpose:** Compute exact line totals and goods subtotal using `Decimal` arithmetic.
- **Behavior:** Separates goods subtotal, approved discounts, freight, and taxes. Marks unknown freight/tax charges explicitly as `pending` and never promises an unverified delivery date.

### `search_knowledge(organisation_id, query, filters)`
- **Purpose:** Query active company documents via hybrid RAG (`pgvector` + BM25 + reranker).
- **Behavior:** Returns tenant-scoped passages with `document_id`, `version_id`, `page_number`/`row_reference`, and conflict/expiry flags.

---

## 3. Execution Guardrails

- **Per-run call limits:** Cap tool invocations per workflow run to prevent infinite model loops.
- **No dynamic SQL / shell / arbitrary URLs:** Tools expose strictly typed parameters only.
- **Audit logging:** Every tool invocation logs `correlation_id`, tool name, redacted args, duration, outcome, and error code in `tool_calls`.
- **Explicit fallback:** When a tool fails validation or returns an ambiguous match/shortfall, surface a structured manual task to the sales rep rather than retrying blindly.
