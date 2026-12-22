# Model & Configuration Comparison — EnquiryOS

*Status: Pending — Planned for Modules 08, 09, and 10.*
*Reference: `EnquiryOS_PRD.pdf`, Pages 10–12, 17.*

---

## 1. Retrieval Strategy Matrix (Module 04 / 09)

| Configuration | Recall@5 | Citation Accuracy | Missed SKU Codes | p95 Latency | Notes |
|---|---|---|---|---|---|
| Vector-only (`pgvector`, BGE) | Pending | Pending | Pending | Pending | Baseline semantic |
| Keyword-only (BM25) | Pending | Pending | Pending | Pending | Exact SKU / GSM match |
| Hybrid (Vector + BM25 + RRF) | Pending | Pending | Pending | Pending | Combined ranking |
| Hybrid + BGE Reranker | Pending | Pending | Pending | Pending | Target configuration |

---

## 2. Intent Classifier Matrix (Module 10, 10 Classes)

*Dataset: 1,000–3,000 examples split 70/15/15 by template family and conversation; Module 09 workflow suite kept separate.*

| Experiment | Macro-F1 | Worst Class F1 | Warmed p95 Latency | Fallback Rate | Cost / 1k (incl. fallback) | Decision |
|---|---|---|---|---|---|---|
| Baseline 1: TF-IDF + Logistic Regression | Pending | Pending | Pending | Pending | Pending | — |
| Baseline 2: Hosted LLM (fixed prompt) | Pending | Pending | Pending | N/A | Pending | — |
| Exp 1: Compact Text Encoder (PyTorch/HF) | Pending | Pending | Pending | Pending | Pending | — |
| Exp 2: Small Instruct + LoRA/QLoRA (optional GPU) | Pending | Pending | Pending | Pending | Pending | — |
| Exp 3: Quantized Model (optional GPU) | Pending | Pending | Pending | Pending | Pending | — |

---

## 3. Workflow Architecture Matrix (Module 08)

| Configuration | Material Error Rate | Grounded Rate | Avg Latency | Cost / Enquiry | Decision |
|---|---|---|---|---|---|
| Single Stateful Workflow | Pending | Pending | Pending | Pending | — |
| Coordinator + Separate Verifier Agent | Pending | Pending | Pending | Pending | Keep only if errors drop enough to justify cost/latency |
