# Authentication & Authorization — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 03 (Page 5).*

---

## 1. Authentication Model

- **Staff authentication:** Use a managed sign-in provider or hardened server-side sessions (HTTP-only, `SameSite`, `Secure` in production) with short-lived access verification.
- **Active workspace binding:** Every request resolves the user's verified `membership` and binds `organisation_id` server-side. Users cannot spoof `organisation_id` via headers or body parameters.
- **Immediate account revocation:** Disabling a user account (`users.is_active = false` or membership suspension) must block the very next restricted action, even if a ticket or quote draft is already open in the UI.
- **Channel & widget tokens:**
  - Website chat sessions receive scoped conversation tokens limited strictly to their `(organisation_id, session_id)`.
  - Inbound email/WhatsApp adapters authenticate webhooks/OAuth tokens per organisation and map events to verified channel identities.
- **Worker identity:** Celery workers operate under narrowly scoped service identities; LLM tool calls execute under explicit per-job tenant and permission contexts and never receive database superuser access, raw secrets, or arbitrary SQL capability.

---

## 2. Role-Based Access Control (RBAC) Matrix

| Action / Capability | Sales Rep | Approver | Administrator | Worker |
|---|:---:|:---:|:---:|:---:|
| Read assigned tickets | Yes | Yes (all org tickets) | Config/audit view | Scoped job only |
| Edit/correct extracted fields | Yes | Yes | No (unless assigned) | Proposals only |
| Request buyer clarification | Yes | Yes | No | Draft only |
| Create / submit quote draft | Yes | Yes | No | Draft only |
| Approve or reject quote revision | **No** | **Yes** | Separate explicit perm only | **No** |
| Authorize external quote send | **No** | **Yes** | Separate explicit perm only | **No** |
| Undo mistaken ticket merge | Authorised rep | Yes | Yes | **No** |
| Invite/disable staff & assign roles | **No** | **No** | **Yes** | **No** |
| Manage products, policies, rules, connectors | **No** | **No** | **Yes** | **No** |
| View restricted audit trail | Redacted own | Org audit | Org audit | Write events only |

---

## 3. Enforcement Points

Permissions are checked at **three** independent layers:
1. **API Dependency Layer:** FastAPI dependency validates active user, active membership, and endpoint role requirement.
2. **Data Access Layer:** Every SQL query, pgvector similarity query, BM25 query, S3 presigned URL fetch, and Redis key is prefixed/filtered by `organisation_id` (plus PostgreSQL Row-Level Security policies where applicable).
3. **Tool Execution Layer:** Before executing `check_stock`, `get_rate`, `calculate_quote`, `search_knowledge`, or `queue_outbound_send`, the server re-verifies caller/job permissions and business constraints.

---

## 4. Module 03 Mandatory Negative Tests

- **Supplier A vs. Supplier B:** Two fictional suppliers carry the exact same SKU at different unit rates. Supplier A attempting to view Supplier B's ticket, download B's attachment, query B's prices/documents, or approve B's draft must fail cleanly without leaking existence or data.
- **Revoked staff test:** Disable an approver account mid-session while a quote draft is open; the subsequent approval request must fail (`401`/`403`) and record the rejected attempt in the audit trail.
