# Conversation & Workflow Memory — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 02, 04, 08 (Pages 4, 6, 10).*

---

## 1. Memory Tiers

| Memory Type | Storage | Retention & Purpose |
|---|---|---|
| **Current Run Progress** | Redis | Ephemeral progress, streaming event buffer, short-lived caches (`ttl`-bounded) |
| **Workflow Checkpoints** | PostgreSQL | Durable LangGraph pause/resume state across approvals and worker restarts |
| **Confirmed Enquiry Facts** | PostgreSQL (`field_history` + `tickets`) | Structured product, quantity, sizes, GSM, deadline, destination with source message ID, confirmation status, and revision |
| **Conversation History** | PostgreSQL (`messages`) | Original raw messages preserved immutably under tenant retention policy + rolling summary with message references |
| **Customer Memory** | PostgreSQL (`customers`) | Explicit verified preferences per `organisation_id`; staff/customers can correct or delete stored preferences |
| **Semantic Memory** | `pgvector` | Historical relevant excerpts retrieved only when authorized and scoped by `organisation_id` |
| **Business Knowledge** | `pgvector` + BM25 | Versioned company catalogues and policies |

---

## 2. Precedence & Correction Rules

1. **Explicit latest corrections beat older summaries:** If message #1 asks for `500` units and message #7 corrects it to `600`, `field_history` supersedes the `500` entry and marks dependent quotes invalid.
2. **A new order gets its own facts:** Do not bleed quantity, size split, or delivery deadline from an older closed enquiry into a new enquiry automatically.
3. **Never overwrite raw evidence:** Original messages and attachments stay intact while the active ticket state tracks the latest confirmed interpretation.
4. **Scoped retrieval:** When fetching older excerpts, enforce `organisation_id` and retention deletion rules so deleted customer data cannot resurface from semantic memory or caches.
