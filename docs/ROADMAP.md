# Development Roadmap — 10-Week Delivery Plan

*Status: All 12 build modules (Weeks 1–10) implemented and verified (`93/93` pytest, live Supabase PG `0011_module12_pilot`). External textile supplier field validation remains tracked in `PLT-001`.*
*Assumes ~4–6 focused hours per day by one developer (`EnquiryOS_PRD.pdf`, Reference D, Page 18). Completion criteria for every step are the module acceptance tests.*

---

## Schedule Overview

| Week | Module(s) | Focus & Key Deliverable | Acceptance Milestone |
|---|---|---|---|
| **Week 1** | **01** | Text intake, CSV product/rate fixture, deterministic decimal quote calc, offline mock, review UI | Complete case (`USD 2,100.00`), incomplete clarification, size mismatch, stock warning, timeout retention |
| **Week 2** | **02–03** | PostgreSQL + SQLAlchemy migrations, message deduplication, `field_history`, RBAC & tenant isolation | Replay dedup, correction invalidates quote, supplier A isolated from supplier B |
| **Week 3** | **04** | Docling ingestion, section IDs + content hashes, BGE + pgvector, BM25 + RRF + reranker, citations | Edit one policy section; citation updates, old content disappears, deleted rule triggers `"needs review"` |
| **Week 4** | **05** | LangGraph workflow, validated `check_stock`/`get_rate`/`calculate_quote` tools, versioned PDF & approval gate | Rate change (`USD 4.20 → 4.40`) invalidates prior approval; double approval never double-sends |
| **Week 5** | **06** | Web chat SSE, Gmail adapter, `faster-whisper` (EN/HI/Hinglish), images/samples, WhatsApp sim, outbox | Voice note + image + forwarded email confirm-merged into 1 ticket with no double-counted qty |
| **Week 6** | **07–08** | Full staff workspace (5 views), 2-day business calendar follow-ups, Redis/PG checkpoints, 4k token budget | Reply cancels scheduled reminder; 50-message + worker restart keeps latest state & zero duplicate send |
| **Week 7** | **09** | 100-case reviewed eval suite, retrieval & grounding ablations, ops metrics dashboard, redaction | Deliberate stale policy index detected with version/question/unsupported answer and recovered |
| **Week 8** | **10** | 1,000–3,000 intent dataset (10 classes), TF-IDF & hosted baselines, compact encoder (+ optional LoRA) | Frozen test report (F1, p95, cost/1k with fallbacks); publish negative result if baseline wins |
| **Week 9** | **11** | Staged load tests (1, 10, 50 concurrent clients across 2 orgs), failure & replay drills, optional 1M test | Zero duplicate sends under replay/timeouts; before/after latency bottleneck report |
| **Week 10** | **12** | Containerized web/API/worker deploy, HTTPS/backups/alerts, kill switch, 3–5 supplier interviews, release evidence | Clean README demo run, pilot owner recovery rehearsal, architecture & benchmark report + video |

---

## Portfolio & Pilot Milestones

- **End of Week 2:** Core backend persistence + multi-tenant security demonstrated.
- **End of Week 4 (Early Portfolio Demo):** Record a 3-minute text-to-quote demo with RAG citations and human approval.
- **End of Week 10:** Complete sanitized open-source release, benchmark report, model card, failure investigation, and pilot readiness.
