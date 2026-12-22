# Product Requirements Document (PRD) — EnquiryOS v1.0

*Canonical reference: [EnquiryOS_PRD.pdf](../EnquiryOS_PRD.pdf) (22 Dec 2026 / V1.0).*

---

## 1. Product Summary

**EnquiryOS** is an open-source, multimodal AI business enquiry and operations platform. A sales team turns scattered messages, voice notes, emails, spreadsheets, PDFs, and sample photos into one traceable enquiry ticket, a verified quotation draft, and a clear next action.

### First Target Customer & Roles
- **Initial vertical:** Textile and apparel exporters/suppliers (starting with synthetic test data and simulated delivery).
- **Roles:**
  - **Sales Rep:** Receives and reviews enquiries, edits/confirms extracted fields, asks buyers clarifying questions, drafts quotations, and submits them for approval. Cannot approve outbound quotes.
  - **Operations Lead / Approver:** Verifies stock/rates, approves or rejects specific quote revisions, and authorizes external delivery.
  - **Administrator:** Manages staff roles, product catalogues, approved policies, required-field rules, reminder intervals, and channel connectors. (Approval requires an explicit permission.)
  - **Buyer:** Continues using existing channels (website chat, email, voice notes, images, and later WhatsApp).

---

## 2. First End-to-End Demonstration

> *"Can you quote 500 black cotton T-shirts, 220 GSM, delivered to Dubai before 15 January? I'll send the size split later."*

1. EnquiryOS extracts product (`Cotton T-shirt`), quantity (`500`), colour (`Black`), fabric weight (`220 GSM`), destination (`Dubai`), and relative deadline (`before 15 January` → `2027-01-15` using recorded buyer timezone/reference timestamp), while flagging missing fields (`size split`, `printing requirements`).
2. A follow-up supplies `"200 M, 300 L, plain, before 15 January 2027"`.
3. EnquiryOS matches matching product SKUs/variants, validates size totals (`200 + 300 = 500`), checks stock (`check_stock`), retrieves approved tier rates (`get_rate`), and calculates a deterministic goods subtotal (`USD 2,100.00` at `USD 4.20/unit`) with freight, tax, and delivery explicitly unconfirmed.
4. The Operations Lead reviews and approves the exact revision before any outbound action leaves the system.

---

## 3. Product Evaluation Pillars

| Pillar | Success Criteria |
|---|---|
| **Business Outcome** | Reduce staff time from first buyer message to a correct quotation draft (target: 25% lower median staff handling time in pilot vs. manual baseline, including correction time, with no increase in incorrect quotes). |
| **Trust & Determinism** | Every quoted rate traces to an approved rate version; every policy claim cites a document/page/row; missing or conflicting evidence triggers clarification or human review; LLM text never sets prices or reserves stock. |
| **Engineering Rigor** | Record quality, latency, and cost per completed enquiry; maintain reproducible baselines; publish negative results when optimizations fail. |

---

## 4. Scope Boundaries (v1.0)

### Included in v1.0
- 12 incremental build modules ([01](modules/01-enquiry-processing.md)–[12](modules/12-deployment.md))
- Website chat (SSE), email (Gmail test integration), voice notes/audio (faster-whisper: English, Hindi, Hinglish), reference images/samples, PDF/text/CSV ingestion, and simulated + test WhatsApp adapter
- Hybrid RAG (vector + BM25 + RRF + reranking) with incremental section-level indexing and source citations
- LangGraph workflow coordination, revision-bound approvals, transactional outbox, and follow-up reminders
- Engineering evaluation suite, observability traces, and small-model intent classification experiment (10 classes)

### Explicitly Deferred
- Kubernetes, complex microservices, or Kafka
- Training foundation models from scratch or building a custom vector database
- Live AI voice/telephone agents
- Self-service SaaS billing or visual drag-and-drop workflow builder
- Multi-industry expansion before the textile supplier workflow demonstrates measurable value

---

## 5. Quality Gates & Targets (Unmeasured Proposed Thresholds)

*Note: No production or pilot measurements exist yet. All targets below are proposed release gates from Reference C of `EnquiryOS_PRD.pdf`.*

### Mandatory Critical Checks (Block Real Delivery on Failure)
- **Pricing:** `0` incorrect totals in the fixture suite (currency mismatch, fractional rates, quantity tiers, expired discounts, partial stock, stale approval blocking).
- **Isolation:** `0` cross-business reads, writes, retrieved passages, or media links; prompt-injected PDFs cannot escalate permissions or invoke unapproved tools.
- **Delivery:** `0` duplicate tickets or duplicate outbound sends across retries and post-send timeouts.

### Experiment Goals
- **Intent Classification (10 classes):** Macro-F1 `>= 0.90`, warmed `p95 < 500 ms` (including fallback routing).
- **Retrieval:** `Recall@5 >= 90%` across answerable questions.
- **Grounding:** `>= 95%` of factual replies have every material claim supported by citations (with abstention tracked separately).
- **Cost:** `>= 40%` lower total cost per completed enquiry vs. hosted LLM baseline at comparable quality.
