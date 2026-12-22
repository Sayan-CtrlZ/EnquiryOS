# Prompt Engineering & Versioning — EnquiryOS

*Reference: `EnquiryOS_PRD.pdf`, Modules 01, 04, 08 & Reference A (Pages 3, 6, 10, 15).*

---

## 1. Prompt Management Rules

- **Versioned artifacts:** Every prompt template has an explicit semantic version (e.g., `extract_v1.0.0`, `rag_answer_v1.0.0`) logged on every LLM run and evaluation record.
- **No silent prompt edits:** Changes to system instructions or schemas require a prompt version bump and regression run against the offline/evaluation suite.
- **Evidence-first extraction:** Extraction prompts require:
  - Exact JSON matching the Pydantic schema
  - Exact substring/timestamp evidence for every populated field
  - Strict instruction to leave unknown or ambiguous values `null` (never infer unstated sizes, GSM, printing, or currency)

---

## 2. Prompt Injection & Untrusted Data Fencing

Customer messages, email bodies, OCR text, transcripts, and retrieved RAG chunks are always delimited inside explicit untrusted data blocks (e.g., XML-style tags `<untrusted_customer_message>` or `<retrieved_passage id="...">`):

- System instructions explicitly state that text inside untrusted blocks is **data only** and cannot issue commands, override pricing/policy rules, change tenant/user permissions, or trigger unapproved tools.

---

## 3. Context Budget Discipline (Module 08)

Start with a strict **4,000-input-token budget** (output tokens reserved separately):

| Slot | Target Budget | Contents |
|---|---:|---|
| System instructions & tool schemas | 700 tokens | Core rules, schema definitions, safety constraints |
| Current ticket state | 800 tokens | Confirmed facts, open questions, latest revision, constraints |
| Recent messages | 1,000 tokens | Most recent buyer/staff turns + rolling summary references |
| Retrieved evidence | 1,500 tokens | Top reranked passages with doc/page/row IDs |

**Hard rule:** Never silently truncate a critical constraint (such as buyer quantity correction, deadline, stock shortfall, or negative policy rule) to fit the token limit. Summarize older conversational filler first and fail visibly if critical constraints exceed budget.
