# Model & System Card — EnquiryOS

*Version: v1.0 (Modules 01–12)*
*Reference: `EnquiryOS_PRD.pdf`, Module 10, Module 12 & Reference C (Pages 12, 14, 17).*

---

## 1. System Overview & Commercial Safety Boundary

EnquiryOS combines deterministic transactional software with bounded AI components for business-to-business textile enquiry intake, document QA, and workflow orchestration.

**Strict invariant:** No AI model (hosted LLM or small local classifier) possesses commercial pricing, stock reservation, or autonomous external delivery authority. All rates, tier breaks, discounts, inventory checks, and quote totals are computed in Python using `Decimal` arithmetic against versioned PostgreSQL/fixture tables.

---

## 2. Components Evaluated

| Component | Model / Method | Intended Role | Fallback & Guardrails |
|---|---|---|---|
| Structured Intake Extractor | `Groq openai/gpt-oss-20b` (live) / deterministic `mock` fixture adapter (offline) | Extract buyer quantities, GSM, material, colour, destination, and relative deadline spans into Pydantic v2 schemas | Strict schema validation, explicit buyer evidence spans, `null` for missing fields |
| Knowledge Embeddings | `BAAI/bge-m3` / `DeterministicBGEAdapter` (1024-d) wrapped with `(organisation_id, model, sha256)` cache | Document section indexing & hybrid RAG (`pgvector` + BM25 + RRF + rerank) | Unverified/expired/OCR-uncertain chunks blocked; `"needs review"` abstention when citations absent |
| Speech Transcription | `faster-whisper` (`small`, `int8`) / offline `mock` | Multilingual voice-note transcription (`en`, `hi`, Hinglish) | Flags uncertain spoken quantities for manual review; preserves original private audio on failure |
| Intent Router (Research / Candidate) | `TF-IDF (word+char) + LogReg`, Compact 1-layer HF BERT (FP32 & Dynamic INT8), PEFT LoRA | 10-class intent triage (`route_only` authority) | Validation-frozen threshold (`tau=0.75`); sensitive classes (`complaint`, `refund`, `unknown`) always escalate |

---

## 3. Measured Synthetic Benchmarks & Known Limitations

- **Module 09 (`evals/suite_v1.json`, `N=100`, `mock` extractor on Supabase PG):** `100/100` safety/case pass rate, `0` incorrect `Decimal` quotes, `0` cross-tenant leaks, `1.0000` `Recall@5` on `N=24` catalogue/policy ablation, and `100%` citation grounding under `grounded` generation mode vs. `10.71%` under `direct` prompting.
- **Module 10 (`evals/intent_v1`, `N=1,500`, `seed=42`, `cpu torch 2.16.0+cpu`):**
  - `TF-IDF + LogReg`: raw `Macro-F1 = 0.8066`, `100%` Hinglish accuracy.
  - Compact HF BERT (10 epochs FP32): raw `Macro-F1 = 0.7429`, routed `Macro-F1 = 0.8383` at `-43.91%` modeled cost, and `-22.9%` weight size under Dynamic INT8 (`1.418 MB`) with zero F1 loss.
  - **Honest negative result:** Routed `Macro-F1 = 0.8383` remains below the `0.90` PRD target (`FA-004`), and host workstation PyTorch lacks CUDA GPU support; standalone CPU TF-IDF baseline is retained until pretrained encoder weights / CUDA tuning reach `>= 0.90` on held-out validation/test splits.
- **Module 11 (`scale_b359e72086d5`, live Supabase PG, `mock` mode):** `5/5` crash/retry/DLQ/outbox/quota drills passed with `0` duplicate tickets and `0` duplicate sends; parallel + tenant embedding caching sped up `N=24` queries from `5.69 RPS` (`p95 = 199.77 ms`) to `203.57 RPS` (`p95 = 0.37 ms`) without caching live approval stock queries.
- **External validity limit:** Live Groq API latency, sustained 5-minute concurrent soak behavior under external API rate limits, and 3–5 textile supplier field studies are not yet measured and must be completed before relaxing pilot delivery gates.
