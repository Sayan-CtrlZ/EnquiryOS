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

## 2. Application & Infrastructure Metrics (Prometheus / Grafana)

- **API:** Request rate, error rate (`4xx`/`5xx`), `p50`/`p95`/`p99` latency, active SSE streams.
- **Queues & Workers:** Celery queue depth, wait time, task duration by pool (`default` vs. `media`), retry counts, dead-letter/quarantined job count.
- **Outbox & Delivery:** Pending outbox age, reconciled unknown deliveries, failed sends.
- **Database & Cache:** Connection pool saturation, slow query alerts, Redis memory and embedding cache hit rate.

---

## 3. AI & Operational Telemetry (Langfuse / Internal Dashboard)

- **Per-Stage Timings:** Intent classification, embedding generation, hybrid search, reranking, inventory/rate lookup, LLM generation, verification.
- **Spend & Usage:** Input/output tokens, cached tokens, cost per completed enquiry, model fallback rate.
- **Quality & Safety Signals:** Tool failure rate, unsupported-answer escalation rate, staff field correction rate, quote rejection rate.
- **Privacy Rule:** Strip bearer tokens, API keys, and raw private buyer PII from routine metrics and exported trace views.
