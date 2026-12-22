# Module 08 — Keep Context Small and Recoverable

*Status: Completed | Prerequisite: Module 07 | Target Schedule: Week 6*
*Reference: `EnquiryOS_PRD.pdf`, Page 10.*

---

## Goal

Ensure multi-day enquiries with dozens of messages and edits preserve exact latest facts, recover cleanly from worker crashes mid-approval, and avoid sending bloated conversation histories to the LLM.

---

## Core Requirements

1. **Tiered Memory Architecture:**
   - **Redis:** Temporary job progress and short-lived cache entries.
   - **PostgreSQL Checkpoints:** Durable LangGraph checkpoints before every pause or external action.
   - **Confirmed Facts:** Store quantity, deadline, product, and preferences with source message, confirmation status, and revision; explicit corrections supersede older summaries; new orders get isolated facts.
   - **Conversation Retention & Summaries:** Persist raw messages under tenant retention rules; keep rolling summaries with message references; retrieve older excerpts only when relevant and authorized; support editing/removing customer preferences.
2. **4,000-Token Input Budget:**
   - `700` instructions & tool schemas | `800` current ticket state | `1,000` recent messages | `1,500` retrieved evidence (output reserved separately).
   - Never silently truncate a critical constraint (deadline, quantity correction, negative policy rule).
3. **Coordinator & Verifier Comparison:**
   - Strictly typed state (`ticket_id`, `intent`, `open_questions`, `evidence_ids`, `tool_results`, `revision`, `pending_approval`, `error_count`). Only coordinator advances state.
   - Benchmark single workflow vs. separate verifier agent on the same test set; retain verifier only if error reduction justifies extra latency and cost.
   - Limit repeated tool calls and route loops to staff.

---

## Acceptance Test

- Simulate a `50`-message conversation including a buyer quantity correction and an irrelevant uploaded document.
- Crash/restart the Celery worker while the workflow is paused awaiting approval.
- Verify: latest corrected quantity is retained, irrelevant document does not corrupt evidence, exactly **one** pending approval/action exists, zero duplicate sends occur, and token consumption is measurably lower than full-history prompting.

---

## Implemented Files & Behavior

- **Schema & RLS Migration:** [db/models.py](../../db/models.py) & [0007_module08_memory.py](../../db/migrations/versions/0007_module08_memory.py) (`customer_preferences`, `conversation_summaries`, `messages.is_redacted` / `retention_expires_at`, extended `workflow_runs` & `checkpoints` recovery columns, and tenant RLS policies).
- **Tiered Memory, Redis & 4k Prompt Budget:** [redis_store.py](../../apps/api/memory/redis_store.py), [budget.py](../../apps/api/memory/budget.py) (`700` instructions / `800` state / `1,000` messages / `1,500` evidence, refusing silent truncation of critical constraints), and [service.py](../../apps/api/memory/service.py) (rolling summaries with source message refs, superseded correction history, irrelevant-doc filtering, customer preference CRUD + cache purge, retention enforcement, and cross-order fact isolation).
- **Coordinator Recovery, Loop Guard & Verifier Benchmark:** [graph.py](../../apps/api/workflow/graph.py), [tools.py](../../apps/api/workflow/tools.py) (`TOOL_LOOP_DETECTED`), [recovery.py](../../apps/api/workflow/recovery.py), [verifier_benchmark.py](../../apps/api/workflow/verifier_benchmark.py), [routes_memory.py](../../apps/api/routes_memory.py), and [tasks.py](../../workers/tasks.py).
- **UI Workspace Controls:** `Context Memory & 4k Prompt Budget`, remembered buyer preferences editor/delete, and checkpoint resume controls in [TicketsWorkspace.tsx](../../apps/web/src/components/TicketsWorkspace.tsx), plus scoped client caching & Cookie notice ([workspaceCache.ts](../../apps/web/src/services/workspaceCache.ts), [CookieConsentBanner.tsx](../../apps/web/src/components/CookieConsentBanner.tsx)).
- **Tests:** [test_module08_budget.py](../../tests/unit/test_module08_budget.py), [test_module08_memory.py](../../tests/integration/test_module08_memory.py), and [test_module08_acceptance.py](../../tests/e2e/test_module08_acceptance.py).
