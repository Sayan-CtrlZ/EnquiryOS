# Module 11 — Test Speed and Failure Recovery

*Status: Completed | Prerequisite: Module 09 + Chosen Model | Target Schedule: Week 9*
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

---

## Implemented Architecture & Measured Verification (`0010_module11_scale`)

- **Schema & RLS:** Added `job_executions` and `scalability_runs` with PostgreSQL Row-Level Security in `0010_module11_scale.py` and ORM models in [db/models.py](../../db/models.py).
- **Caching, Pooling & Quotas:**
  - `CachedEmbeddingProvider` in [apps/api/knowledge/embedder.py](../../apps/api/knowledge/embedder.py) caches query/section embeddings strictly by `(organisation_id, model, sha256(text))`; quote approvals and stock verification still bypass caches to read live DB inventory.
  - Configurable PostgreSQL pooling (`db_pool_size=10`, `db_max_overflow=20`, `db_pool_timeout_seconds=30.0`) + SQLite `PRAGMA busy_timeout=15000` in [db/session.py](../../db/session.py).
  - Per-organisation sliding-window RPM rate limit & pending queue depth backpressure (`HTTP 429` + `Retry-After`) in [apps/api/scalability/resilience.py](../../apps/api/scalability/resilience.py).
- **Queue Separation & Observability:**
  - Isolated Celery queues (`default` for workflow/outbox/retry vs. `media` for heavy OCR/STT/attachments, plus `dlq` quarantine after `3` jittered exponential retries) in [workers/tasks.py](../../workers/tasks.py).
  - Thread-safe Prometheus text endpoint (`GET /metrics`), job locator (`GET /v1/scalability/jobs`), benchmark runner (`POST /v1/scalability/runs`), and multi-container Docker/Compose stack ([infra/docker-compose.yml](../../infra/docker-compose.yml), [ScaleWorkspace.tsx](../../apps/web/src/components/ScaleWorkspace.tsx)).
- **Live Supabase PG Benchmark (`scale_b359e72086d5`, `Windows AMD64 / 12 cores / Python 3.12.16`, `provider_mode="mock"`, `events_per_tier=50`):**
  - Staged concurrency (`1x / 10x / 50x` across 2 synthetic orgs, `60/20/10/10` mix, workstation burst rather than 5-minute sustained live-API soak): `0.0%` error rate, ack `p95 <= 0.03 ms`, completion `p95 = 4.04 ms` / `p99 = 4.79 ms` (`2,433.88 RPS` at `50x`).
  - Optimization A/B (`N=24`): `unoptimized_sequential` (`p95=199.77 ms`, `5.69 RPS`, `24` embed calls) vs. `optimized_parallel_cached` (`p95=0.37 ms`, `203.57 RPS`, `4` embed calls / `20` cache hits, `stock_cache_bypassed_for_approval=true`).
  - Recovery drills: `5/5` passed (`crash_after_quote_replay`, `transient_429_recovery`, `persistent_s3_quarantine`, `outbox_timeout_reconcile`, `org_quota_backpressure`) with `0` duplicate tickets and `0` duplicate outbox sends.
  - Incremental index (`300` sections in `6` batches -> `1` edited section): `1` changed chunk, `299` reused chunks, `1.318 MB` estimated index footprint, `query_p95_ms=21754.43 ms` over cold remote Supabase `NullPool` TLS when `bypass_cache=True` (motivating `QueuePool` + warmed caches in production).
