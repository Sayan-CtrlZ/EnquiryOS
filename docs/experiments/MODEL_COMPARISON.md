# Model & Configuration Comparison — EnquiryOS

*Status: Partial — Modules 08, 09, and 10 empirical comparisons recorded (`mock` / offline & local CPU `torch 2.16.0+cpu`). Module 11 load & concurrency suite pending.*
*Reference: `EnquiryOS_PRD.pdf`, Pages 10–12, 17.*

---

## 1. Retrieval Strategy Matrix (Module 09 Measured, `N=24`)

| Configuration | Recall@5 | Citation Accuracy | Missed SKU Codes | p95 Latency | Notes |
|---|---|---|---|---|---|
| Vector-only (`deterministic`, `top_k=5`) | `1.0000` | `1.0000` (Top-1 `0.9167`) | `0` | `719.64 ms` | Remote Supabase PG TLS roundtrip |
| Keyword-only (BM25) | `1.0000` | `1.0000` (Top-1 `1.0000`) | `0` | `690.94 ms` | Exact SKU & keyword match |
| Hybrid (Vector + BM25 + RRF) | `1.0000` | `1.0000` (Top-1 `0.9583`) | `0` | `710.47 ms` | Combined ranking |
| Hybrid + Reranker | `1.0000` | `1.0000` (Top-1 `0.9583`) | `0` | `679.32 ms` | Retained default (lowest p95) |

---

## 2. Intent Classifier Matrix (Module 10, 10 Classes, `N=230` Held-Out Test)

*Dataset: `evals/intent_v1` (`1,500` examples split `1,050 / 220 / 230` by `template_family` and `conversation_group`, strictly isolated from Module 09; `seed=42`, `cpu (torch 2.16.0+cpu)`, frozen val threshold `tau=0.75`, always escalate `complaint`/`refund`/`unknown`).*

| Experiment | Macro-F1 (Routed) | Worst Class F1 | Warmed p95 (E2E p95) | Fallback Rate | Cost / 1k (incl. fallback) | Decision |
|---|---|---|---|---|---|---|
| Baseline 1: TF-IDF (word+char) + LogReg | `0.8066` (`0.7513`) | `order_tracking` (`0.5000`) | `3.344 ms` (`423.55 ms`) | `96.09%` | `$0.1132` | Retained standalone CPU baseline (`100%` Hinglish acc) |
| Baseline 2: Hosted LLM (Fixed Prompt Proxy) | `0.7513` (`0.7513`) | `general_question` (`0.5000`) | `422.21 ms` (`422.21 ms`) | `0.00%` | `$0.1157` | Offline reference (`180` in / `12` out tok) |
| Exp 1: Compact HF Encoder (PyTorch FP32, 10 ep) | `0.7429` (`0.8383`) | `technical_support` (`0.4138`) | `1.694 ms` (`421.26 ms`) | `54.35%` | `$0.0649` | `-43.91%` cost, `95%` Hinglish acc; `negative_result` (`< 0.90` Macro-F1 gate) |
| Exp 1b: Compact HF Encoder (Dynamic INT8) | `0.7429` (`0.8383`) | `technical_support` (`0.4138`) | `2.208 ms` (`421.78 ms`) | `55.22%` | `$0.0659` | `-22.9%` weight size (`1.838 -> 1.418 MB`), zero F1 loss |
| Exp 2: PEFT LoRA (`r=8`, scratch backbone, CPU) | `0.1112` (`0.7513`) | `quotation` (`0.0000`) | `3.573 ms` (`424.10 ms`) | `100.0%` | `$0.1177` | `9,482 / 621,076` (`1.53%`) params; requires pretrained backbone/CUDA build |

---

## 3. Workflow Architecture Matrix (Module 08)

| Configuration | Material Error Rate | Grounded Rate | Avg Latency | Cost / Enquiry | Decision |
|---|---|---|---|---|---|
| Single Stateful Workflow | Pending | Pending | Pending | Pending | — |
| Coordinator + Separate Verifier Agent | Pending | Pending | Pending | Pending | Keep only if errors drop enough to justify cost/latency |
