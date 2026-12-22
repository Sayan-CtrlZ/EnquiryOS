# Module 11 — Test Speed and Failure Recovery

*Status: Not Started | Prerequisite: Module 09 + Chosen Model | Target Schedule: Week 9*
*Reference: `EnquiryOS_PRD.pdf`, Page 13.*

---

## Goal

Measure system bottlenecks under multi-tenant concurrent load and prove data safety and zero duplicate external actions under worker crashes, rate limits, and downstream outages.

---

## Core Requirements

1. **Staged Load & Latency Benchmarks:**
   - Synthetic customers across `2` organisations at `1`, `10`, and `50` concurrent clients (`5` minutes each after warm-up).
   - Workload mix: `60%` text enquiries, `20%` document/RAG questions, `10%` media (audio/image), `10%` quote reviews.
   - Report throughput, queue wait, error rate, `p50`/`p95`/`p99`, resource utilization, cost per completed enquiry, and separate **acknowledgement**, **first useful output**, and **final completion** timings (clearly labelling mocked vs. live provider runs).
2. **Targeted Optimizations & Scaling:**
   - Benchmark async I/O, parallel independent reads, batching, connection pooling, and `(organisation_id, model, content_hash)` embedding caches (never cache stale stock for approvals).
   - Separate stateless FastAPI replicas from specialized worker pools (OCR, STT, model calls) with backpressure and per-organisation quotas.
3. **Failure & Recovery Drills:**
   - Kill a worker right after saving a quote and replay the event.
   - Simulate provider rate limits, timeouts, and S3 outage; retry transient failures up to `3` times with backoff + jitter; quarantine exhausted jobs; reconcile uncertain external writes before retry.
   - *Optional scale test:* Seed synthetic document sections in batches (up to 1M if hardware permits, stating actual scale), update one section, and report changed rows, embedding calls, query time, and index size.

---

## Acceptance Test

- Every acknowledged inbound event ends up cleanly identifiable as `completed`, `pending`, or `failed` with an explicit reason.
- Zero duplicate external sends across all replay and timeout drills.
- Publish before-and-after bottleneck report stating hardware, concurrency, and provider settings.
