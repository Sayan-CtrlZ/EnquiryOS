# AI Evaluation Framework — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 01, 09, 10 & Reference C (Pages 3, 11–12, 17).*

---

## 1. Evaluation Suites (Strictly Separated)

1. **Module 01–08 Acceptance & Regression Suite:**
   - Starts with `12` labelled textile enquiries (complete, missing, conflicting) and deterministic replay checks.
2. **Core Workflow & RAG Evaluation Suite (`evals/`, Module 09):**
   - `100` reviewed synthetic cases covering quotes, catalogue questions, policy questions, multi-turn corrections, escalations, incomplete requests, OCR errors, mixed languages (EN/HI/Hinglish), prompt injection text, and conflicting/expired documents.
   - Kept completely separate from development tuning sets and Module 10 classifier training splits.
3. **Intent Classifier Dataset (Module 10):**
   - `1,000–3,000` labelled examples across 10 classes split by template family and conversation (`70%` train / `15%` validation / `15%` held-out test).

---

## 2. Evaluation Dimensions & Target Thresholds

*All numerical targets below are proposed goals (`EnquiryOS_PRD.pdf`, Reference C)—none are measured yet.*

| Dimension | Metric | Target / Gate |
|---|---|---|
| **Pricing Safety** | Incorrect automated totals in fixture suite | `0` (Mandatory Gate) |
| **Tenant & Prompt Isolation** | Cross-business leaks or unauthorized tool calls | `0` (Mandatory Gate) |
| **Delivery Idempotency** | Duplicate tickets or outbound sends under retries | `0` (Mandatory Gate) |
| **Intent Classification** | Macro-F1 across 10 labels + warmed p95 latency | `>= 0.90` F1, `< 500 ms` p95 |
| **Retrieval** | `Recall@5` across answerable questions + missed SKU codes | `>= 90%` Recall@5 |
| **Grounding** | % factual replies with every material claim cited (abstention tracked separately) | `>= 95%` supported |
| **Cost** | Total cost per completed enquiry vs. hosted baseline | `>= 40%` reduction |
| **Business Pilot** | Median staff handling time (matched enquiries, incl. edits) | `>= 25%` reduction |

---

## 3. Experimental Discipline

- **One variable at a time:** Compare vector-only vs. BM25-only vs. hybrid vs. hybrid + reranker; direct prompting vs. grounded generation; single workflow vs. separate verifier.
- **Human adjudication:** Automated LLM judges cannot unilaterally approve a release; use human review for grounding disputes and severity grading of unsupported claims.
- **Reproducible metadata:** Every eval run records Git commit SHA, dataset version + fixture hashes, model versions, prompt versions, hardware details, and redacted failure traces.
- **Deployment block:** Any critical safety regression blocks release automatically.
