# Module 08 — Keep Context Small and Recoverable

*Status: Not Started | Prerequisite: Module 07 | Target Schedule: Week 6*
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
