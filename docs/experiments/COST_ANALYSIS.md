# Cost Analysis — EnquiryOS

*Status: Pending — No live cost measurements collected yet.*
*Reference: `EnquiryOS_PRD.pdf`, Modules 08, 09, 10, 11 & Reference C (Pages 10–13, 17).*

---

## 1. Accounting Scope

Total cost per completed enquiry **must** include all components on the same workload:
- Hosted LLM input/output/cached tokens (extraction, retrieval synthesis, drafting, fallbacks)
- Embedding & reranking compute/API calls (excluding unchanged cached sections)
- Speech-to-text (`faster-whisper`) & OCR (`Docling`) worker compute
- Retry overhead on transient errors
- Self-hosted GPU / inference compute (when evaluating fine-tuned models in Module 10)

---

## 2. Primary Cost Experiments

1. **Context Window Budgeting (Module 08):**
   - Compare full-history prompting vs. `4,000`-token structured state + rolling summary over the `50`-message simulation.
2. **Embedding Caching & Incremental Indexing (Module 04 / 11):**
   - Measure saved embedding calls when updating 1 policy section and caching repeated query embeddings by `(organisation_id, model, content_hash)`.
3. **Small Classifier Routing vs. Hosted LLM (Module 10):**
   - Target: `>= 40%` reduction in total cost per completed enquiry vs. hosted baseline at comparable quality.
   - *Strict rule:* If fallback calls to the hosted LLM erase net cost savings, document the result here and retain the simpler baseline.

---

## 3. Measured Cost Table (Pending)

| Workload / Config | Model Calls | Avg Input Tokens | Avg Output Tokens | Fallback % | Total Cost / 1,000 Enquiries | Notes |
|---|---|---|---|---|---|---|
| Hosted LLM Baseline | Pending | Pending | Pending | Pending | Pending | To be measured in M09/M10 |
