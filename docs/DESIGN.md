# Product & UI Design Direction — EnquiryOS

---

## 1. Design Philosophy

EnquiryOS should feel fast, quiet, and operationally trustworthy—inspired by **Linear**, **Vercel**, and modern B2B support workspaces. Every screen prioritizes scannability, traceability, and unambiguous action states so staff immediately know:

1. **Which buyers are waiting?**
2. **Who owns each enquiry?**
3. **What is missing, blocked, or ready for approval?**

---

## 2. Visual System

- **Palette:** Pure `shadcn/ui` monochrome neutral palette with Light + Dark mode toggle — crisp white (`#FFFFFF` / `oklch(1 0 0)`) and zinc-black (`#18181B`) primary controls in light mode, and neutral dark charcoal (`oklch(0.145 0 0)` / `oklch(0.205 0 0)`) with high-contrast light controls in dark mode.
- **Typography:** `Inter` or `Geist` for UI and prose; monospace (`JetBrains Mono` / `Geist Mono`) for SKUs, currency calculations, trace IDs, and revisions. Strong black/near-black primary text for effortless scanning.
- **Borders & Layout:** Minimal `1px` hairline borders, subtle rounded corners, collapsible left navigation sidebar, and responsive split-screen layouts down to phone width.
- **Accessibility:** Keyboard-navigable queues and review panels; status indicators always pair colour with explicit text labels/badges/icons (never colour-only).

---

## 3. Core Workspace Screens (Module 01 → Module 07)

### Live Extraction Sandbox Architecture
- Dedicated side-by-side workspace supporting immediate enquiry evaluation without requiring ticket ingestion first:
  - Raw buyer message composer (plus optional prior-message follow-up & scenario presets)
  - Original message preservation with clickable evidence span highlighting
  - Editable structured extraction panel (`product`, `colour`, `material`, `GSM`, `size split`, `printing`, `destination`, `deadline`, `total`)
  - Validation issues & generated concise clarification question
  - Deterministic quote breakdown (`line calculations`, `goods subtotal`, `unconfirmed freight/tax/delivery`, `stock timestamp`)
  - Provider selector (`Groq Live (openai/gpt-oss-20b)` or `Offline Fixture Adapter`), elapsed latency & token usage readout

### Implemented Workspace Navigation (`apps/web`, Modules 01–12)
| Screen | Primary Purpose |
|---|---|
| **Overview** | Counts for `New`, `Waiting`, `Overdue`, `Awaiting Approval`, and `Closed` tickets; filterable by assignee, channel, and date; clicking a card opens the queue. |
| **Inbox** | Split screen for active multimodal threads (transcripts, images, PDFs, email headers, WebChat SSE), `field_history` evidence, rolling memory budget & customer preferences, and follow-up reminders. |
| **Pipeline** | Searchable table & stage board showing owner, age, deadline, next action, and explicit `422` transition errors on invalid moves. |
| **Products & Quotes** | CSV/catalogue import preview, quantity price breaks, rate history, stock timestamps, side-by-side quote revision diff, `fpdf2` PDF download, and approval/send controls. |
| **Knowledge** | Document versions, ingestion job statuses (`queued`/`processing`/`ready`/`failed`), hybrid search (`vector`/`bm25`/`hybrid_rerank`), and click-to-view source excerpts. |
| **Quality & Evals** | Retrieval/generation ablation runner, stale-policy regression check, deployment safety gates, human release sign-off, and redacted failure traces. |
| **Intent Routing** | 10-class intent dataset manifest (`evals/intent_v1`), TF-IDF/Hosted/BERT/INT8/LoRA comparisons, threshold tuning, and `route_only` live classifier probe. |
| **Scale & Recovery** | Staged `1/10/50` 2-org load runner, before/after optimization A/B, 5 crash/retry/DLQ/outbox/quota drills, index scale probe, and job tracker. |
| **Pilot & Ops** | Instant external-send kill switch, rollout stages (`shadow`/`draft_only`/`limited_approved_sends`), readiness alerts, DLQ job recovery, quote citation tracer, verifiable erasure, isolated backup restoration, and named-owner issues register. |
| **Admin & Audit** | Staff roles, redacted audit trail viewer, retention & reminder policy controls, and channel connector status. |
| **Enquiry Simulator** | Interactive extraction & deterministic `Decimal` quotation sandbox backed by live Groq / offline fixture evaluation against catalog SKUs and tier rates. |

---

## 4. UX Trust Patterns

- **Evidence on click:** Extracted fields highlight the exact span/transcript timestamp; RAG answers open the exact document page/row excerpt.
- **Safe states:** Explicit loading, empty, timeout, and manual-entry fallback states—never silently overwrite user edits or lose raw buyer text.
- **Explicit block reasons:** When **Approve** or **Send** is disabled, display the exact missing field, stock shortfall, expired rate, or stale revision causing the block.
