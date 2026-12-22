# Small-Model Intent Classification & Fine-Tuning — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Module 10 (Page 12).*

---

## 1. Objective

Determine empirically whether routine enquiry intent routing can be handled **faster and cheaper** by a compact or fine-tuned small model without sacrificing recall on critical/ambiguous enquiries.

**Strict scope limit:** The intent model selects a workflow route only. It never computes prices, overrides rules, or approves outbound actions.

---

## 2. Ten Intent Labels

1. `product_enquiry`
2. `quotation`
3. `order_tracking`
4. `complaint`
5. `refund`
6. `technical_support`
7. `payment`
8. `general_question`
9. `spam`
10. `unknown` (including ambiguous / multi-intent messages requiring escalation)

---

## 3. Dataset Construction

- **Size:** `1,000–3,000` labelled examples using synthetic data, appropriately licensed public datasets, and anonymized/permissioned inputs (synthetic only in the public repository).
- **Quality controls:** Explicit positive examples and counterexamples per label; manual spot-review of every class; strict deduplication.
- **Leak-free splitting:** Group by template family and conversation thread (`70%` train / `15%` validation / `15%` held-out test). Keep the Module 09 workflow suite strictly separate.

---

## 4. Model Ladder & Routing Experiment

| Stage | Model | Purpose |
|---|---|---|
| **Baseline 1** | TF-IDF + Logistic Regression | Fast CPU classical baseline |
| **Baseline 2** | Hosted LLM (fixed prompt) | High-capability cost/latency upper reference |
| **Experiment 1** | Compact text encoder (e.g., DistilBERT / multilingual encoder via PyTorch + HF) | Low-latency classifier; inspect minority classes & Hinglish errors |
| **Experiment 2 (Optional GPU)** | Small instruct SLM (e.g., Qwen) with LoRA / QLoRA + quantization | Track GPU memory, warm-up, throughput, accuracy |

### Confidence Routing & Honest Accounting
- Select confidence threshold on the validation set; route low-confidence cases to the stronger hosted model or staff, and always escalate sensitive classes (e.g., complaints/refunds/unknown) per explicit rules.
- **End-to-end cost & latency accounting:** Include fallback hosted calls in total p95 latency and cost per `1,000` classifications.
- **Negative-result rule:** Freeze settings before running the held-out test. If total savings disappear after fallback overhead, retain the simpler baseline and publish the negative result in `docs/experiments/`.
