# ADR 001: Database & Vector Storage Selection

- **Status:** Accepted (Planned for Module 02 / Module 04)
- **Date:** 2026-12-22
- **Context:** EnquiryOS needs ACID transactions for tickets, `field_history`, inventory snapshots, rate versions, approvals, outbox delivery, audit logs, and LangGraph checkpoints, alongside semantic vector search and exact-term keyword search for RAG.

---

## Decision

1. **Use PostgreSQL as the primary operational database** (via SQLAlchemy 2.x + Alembic) starting in **Module 02**.
2. **Use `pgvector` inside PostgreSQL** for vector embeddings starting in **Module 04**, paired with PostgreSQL full-text/BM25 keyword retrieval initially.
3. **Defer OpenSearch** until basic hybrid retrieval tests work and an explicit BM25 comparison benchmark justifies an external search cluster.

---

## Rationale

- **Transactional integrity:** Keeping business records, embeddings metadata (`section_id`, `version_id`, `is_active`, `content_hash`), and outbox state in one transactional database eliminates distributed sync bugs during version switches and tenant deletes.
- **Tenant isolation:** PostgreSQL filters and Row-Level Security enforce `organisation_id` boundaries uniformly across tickets, rates, and vector chunks.
- **Operational simplicity:** Avoids running and securing a separate vector database or search cluster in early modules.

---

## Consequences

- Must track `embedding_model` and `embedding_dim` alongside `pgvector` columns so model upgrades remain explicit and safe.
- At very large passage counts (tested optionally in Module 11), `pgvector` HNSW/IVFFlat index tuning and OpenSearch offloads remain cleanly pluggable behind the retrieval service interface.
