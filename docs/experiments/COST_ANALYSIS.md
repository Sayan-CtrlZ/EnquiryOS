# Cost Analysis — EnquiryOS

*Status: Partial — Modules 08, 09, 10, and 11 synthetic cost and cache savings measurements recorded (`mock` / CPU local inference + modeled hosted token accounting). Sustained live Groq load spend remains pending.*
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

## 3. Measured Cost Table

| Workload / Config | Model Calls | Avg Input Tokens | Avg Output Tokens | Fallback % | Total Cost / 1,000 Enquiries | Notes |
|---|---|---|---|---|---|---|
| Hosted LLM Fixed-Prompt Proxy (M10) | `1,000` | `180` | `12` | `0.00%` | `$0.1157` | Modeled at `$0.59 / 1M` in, `$0.79 / 1M` out |
| Compact HF Encoder FP32 Router (`tau=0.75`, M10) | `456` local + `544` fallback | `~98` avg | `~6.5` avg | `54.35%` | `$0.0649` (`-43.91%`) | Honest negative-result gate triggered (`routed_macro_f1=0.8383 < 0.90` target) |
| Compact HF Encoder INT8 Router (`tau=0.75`, M10) | `448` local + `552` fallback | `~99` avg | `~6.6` avg | `55.22%` | `$0.0659` (`-43.04%`) | Zero F1 loss vs FP32; retains `tfidf_logreg` standalone baseline until `>=0.90` F1 met |
| TF-IDF + LogReg Router at `tau=0.75` (M10) | `39` local + `961` fallback | `~173` avg | `~11.5` avg | `96.09%` | `$0.1132` (`-2.16%`) | Uncalibrated multi-class probabilities trigger fallback savings collapse; negative result logged |
| Embedding Cache + Parallel A/B (M11, Live PG) | `4` misses / `20` hits (`N=24`) | — | — | — | `$0.0000` (`mock` mode) | `83.3%` embedding cache hit rate (`24` -> `4` calls) with approval stock DB reads never cached |
| Incremental 300-Section Update (M11, Live PG) | `1` section embed + `10` queries | — | — | — | `$0.0000` (`mock` mode) | `299/300` (`99.67%`) unchanged section chunks reused without re-embedding |
