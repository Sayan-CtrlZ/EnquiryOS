# Agentic Workflow Design — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 05 & 08 (Pages 7, 10).*

---

## 1. Orchestration Philosophy

EnquiryOS starts with **one stateful LangGraph workflow** rather than sprawling multi-agent swarms. Separate specialist/verifier steps are justified only when benchmark evaluation shows reduced material errors that outweigh added latency and cost.

---

## 2. Typed Workflow State

```text
WorkflowState:
  correlation_id: str
  organisation_id: str
  ticket_id: str
  ticket_revision: int
  intent: str
  extracted_fields: dict
  open_questions: list[str]
  evidence_ids: list[str]
  tool_results: dict
  quote_id: str | None
  quote_revision: int | None
  pending_approval: bool
  error_count: int
```

**Coordinator rule:** Only the workflow coordinator mutates and persists official state transitions. Specialist nodes or tools return structured proposals, evidence, or errors—never direct unvalidated DB writes.

---

## 3. Graph Nodes & Routing

```mermaid
flowchart TD
    A["Intake & Validate"] --> B["Extract Fields + Classify Intent"]
    B --> C{"Enough Info?"}
    C -->|No| D["Draft Concise Clarification"]
    C -->|Yes| E{"Route by Intent"}
    E -->|Policy / FAQ| F["Hybrid RAG + Citation Check"]
    E -->|Quotation| G["Product Match + check_stock + get_rate + calculate_quote"]
    E -->|Complaint / Ambiguous / Escalate| H["Route to Staff Queue"]
    F --> I["Verify Grounding & Rules"]
    G --> I
    I -->|Pass + No Approval Needed| J["Draft Reply"]
    I -->|Fail or Approval Required| K["Human Review / Approval Pause"]
    K -->|Approved| L["Enqueue Outbox Delivery"]
    J --> L
```

---

## 4. Checkpointing, Loops & Human-in-the-Loop

- **Durable Checkpoints:** Persist LangGraph state checkpoints to PostgreSQL at every external action or human-approval pause; keep short-lived run progress in Redis.
- **Recovery:** Worker restarts resume from the last checkpoint without re-running already-approved actions or duplicating outbound sends.
- **Call Caps:** Limit tool calls per run; repeated tool failures increment `error_count` and halt automated steps with a clear manual task for staff.
- **Verifier Experiment (Module 08):** Compare single-pass workflow vs. separate verifier node on the same 100-case suite before keeping an extra LLM hop in production.
