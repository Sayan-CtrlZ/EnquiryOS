# Monitoring & Observability — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 07, 09, 11, 12 & Reference A (Pages 15).*

---

## 1. Correlation Across Boundaries

Every inbound message or API action generates a `correlation_id` propagated through:
- FastAPI HTTP request logs & SSE event payloads
- `tickets`, `messages`, `workflow_runs`, `tool_calls`, `outbox`, and `audit_events`
- Celery task headers and LangGraph checkpoints
- LLM trace spans (Langfuse or structured trace logs)

---

## 2. Application & Infrastructure Metrics (Prometheus & Alert Rules)

Implemented via `GET /metrics` ([apps/api/scalability/metrics.py](../../apps/api/scalability/metrics.py)) and [infra/prometheus/alerts.yml](../../infra/prometheus/alerts.yml):

- **API:** Request rate, HTTP status counts (`4xx`/`5xx`), and route latency histograms/percentiles.
- **Queues & Workers:** Celery queue depth, wait time, duration across `default` and `media` pools, retry counts, and quarantined `dlq` job alerts.
- **Outbox & Delivery:** Pending outbox age, reconciled unknown deliveries, duplicate-send safety zero-tolerance check, and failed-send alerts.
- **Database & Cache:** `QueuePool` / Supabase pooler status, embedding cache hits/misses (`(organisation_id, model, sha256)`), and readiness status (`GET /v1/pilot/readiness`).

---

## 3. AI & Operational Telemetry (Langfuse / Internal Dashboard)

- **Per-Stage Timings:** Intent classification, embedding generation, hybrid search, reranking, inventory/rate lookup, LLM generation, verification.
- **Spend & Usage:** Input/output tokens, cached tokens, cost per completed enquiry, model fallback rate.
- **Quality & Safety Signals:** Tool failure rate, unsupported-answer escalation rate, staff field correction rate, quote rejection rate.
- **Privacy Rule:** Strip bearer tokens, API keys, and raw private buyer PII from routine metrics and exported trace views.
