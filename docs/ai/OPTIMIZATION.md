# Latency, Throughput & Cost Optimization — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 08, 11 (Pages 10, 13).*

---

## 1. Measurement Before Optimization

Every optimization must be benchmarked against an unoptimized baseline using the Module 11 staged workload (`1`, `10`, and `50` concurrent clients across 2 organisations: `60%` text, `20%` document questions, `10%` media, `10%` quote reviews) separating:

- **Time to acknowledgement** (`POST /v1/messages` → `202`)
- **Time to first useful output** (first SSE status / classification / draft)
- **Time to final completion**
- **Queue wait time**, **p50/p95/p99**, error rate, CPU/RAM/GPU usage, and total cost per completed enquiry.

---

## 2. Candidate Techniques (Measured Independently)

1. **Async I/O & Parallel Independent Reads:** Execute independent DB lookups (customer history, stock snapshot, knowledge search) concurrently rather than sequentially.
2. **Database Connection Pooling:** Tune SQLAlchemy pool sizes before scaling FastAPI/Celery worker counts.
3. **Embedding Caching:** Cache query/passage embeddings in Redis keyed by `(organisation_id, embedding_model, content_hash)` to eliminate redundant model calls.
   - *Safety rule:* Never cache or reuse stale `inventory_snapshots` or unverified `rate_versions` when approving quotes.
4. **Incremental Indexing:** Re-embed only modified section IDs + affected neighbors during document updates.
5. **Context Window Budgeting:** Cap input context at ~`4,000` tokens instead of full multi-day conversation dumps.
6. **Model Tiering / Small Classifier Routing:** Offload high-confidence routine intent routing when Module 10 demonstrates real net savings after fallback costs.
7. **Worker Pool Separation & Backpressure:** Separate worker pools for heavy OCR/STT (`Docling`, `faster-whisper`) vs. lightweight API/outbox jobs, enforcing per-organisation quotas and rate limits.
8. **Batching & Quantization (Optional GPU):** Benchmark batch inference and quantized local weights against warm-up and accuracy loss.
