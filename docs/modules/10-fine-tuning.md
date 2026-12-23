# Module 10 — Train a Smaller Intent Model

*Status: Completed (Negative Result Logged Honestly) | Prerequisite: Module 09 | Verified: 2026-12-23*
*Reference: `EnquiryOS_PRD.pdf`, Page 12.*

---

## Goal

Evaluate whether a classical or fine-tuned compact classifier can route the 10 enquiry intents faster and cheaper than a hosted LLM without degrading escalation safety.

*(Classifier only routes workflows—never sets prices or approves actions.)*

---

## Core Requirements

1. **Reproducible 10-Class Dataset (`1,000–3,000` Examples):**
   - Classes: `product_enquiry`, `quotation`, `order_tracking`, `complaint`, `refund`, `technical_support`, `payment`, `general_question`, `spam`, `unknown`.
   - Define positive examples and counterexamples per class; escalate ambiguous/multi-intent inputs.
   - Deduplicate and split by template family and conversation (`70%` train / `15%` val / `15%` held-out test); keep the Module 09 workflow suite strictly isolated.
2. **Baseline & Fine-Tuning Experiments:**
   - **Baseline 1:** TF-IDF + Logistic Regression.
   - **Baseline 2:** Hosted LLM with fixed prompt.
   - **Experiment 1:** Compact text encoder trained with PyTorch + Hugging Face (save seed, hyperparams, learning curves, confusion matrices, minority & mixed-language errors).
   - **Experiment 2 (Optional GPU):** Small instruct SLM adapted with LoRA/QLoRA + separate quantization benchmark (memory, warm-up, throughput, accuracy).
3. **Validation-Tuned Confidence Routing:**
   - Select fallback threshold on validation data; route uncertain or sensitive cases to the stronger hosted model or staff.
   - Include fallback latency and API cost in end-to-end totals.

---

## Acceptance Test

- Freeze hyperparameters and thresholds before running the held-out test set.
- Report macro-F1, per-class F1, confusion matrix, warmed p95 latency, and total cost per `1,000` classifications (including fallbacks).
- If savings disappear after accounting for fallbacks, keep the baseline and publish the negative result honestly.
