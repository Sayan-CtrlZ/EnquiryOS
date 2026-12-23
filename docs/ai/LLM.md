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

- **Primary Hosted LLM Provider (`groq`):** Live Groq Python SDK integration (`openai/gpt-oss-20b` default) wrapped with strict request timeouts, token/cost accounting, and `correlation_id` logging.
- **Deterministic Offline Adapter (`mock`):** Returns fixture-pinned responses for zero-cost offline CI verification (`tests/unit/`, `tests/integration/`, `tests/e2e/`) and deterministic regression benchmarking.
- **Self-Hosted Small Models (`intent_routing/`):** `TF-IDF + Logistic Regression`, compact PyTorch / Hugging Face `BertForSequenceClassification` (FP32 and Dynamic INT8 quantized), and PEFT LoRA adapters evaluated across `evals/intent_v1` in strictly `route_only` mode.

---

## 4. Telemetry & Guardrails

Every gateway call logs (with raw secrets stripped):
- `correlation_id`, `organisation_id`, `provider`, `model_id`, `prompt_version`
- `input_tokens`, `output_tokens`, `latency_ms`, `estimated_cost_usd`
- `status` (`success`, `timeout`, `rate_limited`, `schema_error`)

On timeout or invalid structured output, the gateway returns a typed failure so the workflow preserves the original input and routes to manual entry or retry—never fabricated defaults.
