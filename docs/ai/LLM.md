# LLM Gateway & Provider Abstraction — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 01, 05, 10 & Reference A (Page 15).*

---

## 1. Design Goal

EnquiryOS isolates application logic from vendor LLM APIs behind narrow, strongly-typed Python interfaces so models can be swapped, benchmarked, mocked offline, or replaced by smaller classifiers without rewriting domain workflows.

---

## 2. Gateway Interfaces

All model interactions go through four focused interfaces:

1. **`extract(message_input, schema, context) -> ExtractionResult`**
   - Produces structured Pydantic fields plus exact evidence quotes/spans from the message.
   - Unknown fields stay `None`/empty—never guessed.
2. **`classify(text, labels) -> ClassificationResult`**
   - Outputs one of the 10 intent categories plus confidence score and escalation flag.
   - Backed initially by hosted LLM; benchmarked in Module 10 against TF-IDF + LogReg and fine-tuned compact models with confidence-based fallback.
3. **`embed(texts, model_version) -> list[list[float]]`**
   - Generates multilingual embeddings (`BAAI/bge-m3` or configured model) tagged with explicit model version and vector dimension.
4. **`draft(prompt_bundle, evidence_set) -> DraftResponse`**
   - Generates buyer clarification questions, policy answers with inline citation IDs, or quotation cover messages.

---

## 3. Supported Providers & Modes

- **`mock` (Mandatory Offline Adapter):** Returns deterministic, fixture-pinned responses for Module 01+ unit/integration tests and CI pipelines without network access or API spend.
- **Primary Hosted Provider (Module 01):** Implement one live SDK adapter first (OpenAI or Google Gemini SDK), wrapped with timeouts, token/cost accounting, and correlation IDs.
- **Secondary Hosted Provider (Comparison):** Added when running cross-provider benchmark comparisons in Module 09+.
- **Self-Hosted Small Models (Module 10+):** Compact encoder classifier (PyTorch / Hugging Face) and optional LoRA/QLoRA / vLLM serving for cost and latency experiments.

---

## 4. Telemetry & Guardrails

Every gateway call logs (with raw secrets stripped):
- `correlation_id`, `organisation_id`, `provider`, `model_id`, `prompt_version`
- `input_tokens`, `output_tokens`, `latency_ms`, `estimated_cost_usd`
- `status` (`success`, `timeout`, `rate_limited`, `schema_error`)

On timeout or invalid structured output, the gateway returns a typed failure so the workflow preserves the original input and routes to manual entry or retry—never fabricated defaults.
