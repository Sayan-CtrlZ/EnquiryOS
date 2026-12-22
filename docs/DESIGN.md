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

### Module 01 Prototype (Start Here)
- Single clean workspace with:
  - Raw buyer message input (plus optional fixture selector / scenario loader)
  - Original message preservation panel
  - Editable structured extraction panel (`product`, `colour`, `material`, `GSM`, `size split`, `printing`, `destination`, `deadline`, `total`)
  - Validation issues & generated concise clarification question
  - Deterministic quote breakdown (`line calculations`, `goods subtotal`, `unconfirmed freight/tax/delivery`, `stock timestamp`)
  - Disabled **Send** action + elapsed time and model usage readout

### Full Staff Workspace (Module 07+)
| Screen | Primary Purpose |
|---|---|
| **Overview** | Counts for `New`, `Waiting`, `Overdue`, `Awaiting Approval`, and `Closed` tickets; filterable by assignee, channel, and date; clicking a card opens the queue. |
| **Inbox & Customers** | Three-pane split screen: conversation list, active multimodal thread (transcripts, images, PDFs, email headers), and right-hand details panel (linked contacts, `field_history` corrections, prior enquiries, unmerge control). |
| **Enquiry Pipeline** | Searchable table & stage view showing owner, age, deadline, next action, and reason; explicit transition errors on invalid moves. |
| **Products & Quotes** | CSV/catalogue import preview, quantity price breaks, rate history, stock timestamps, side-by-side quote revision diff, PDF preview, and approval/rejection actions. |
| **Knowledge & Settings** | Document versions, ingestion job statuses (`queued`/`processing`/`ready`/`failed`), click-to-view source excerpts, staff roles, connector health, required fields, approval rules, and reminder intervals. |
| **AI Playground / Evals / Observability** | Internal engineering views to compare RAG modes, inspect per-stage trace timings/costs, and track model benchmark runs. |

---

## 4. UX Trust Patterns

- **Evidence on click:** Extracted fields highlight the exact span/transcript timestamp; RAG answers open the exact document page/row excerpt.
- **Safe states:** Explicit loading, empty, timeout, and manual-entry fallback states—never silently overwrite user edits or lose raw buyer text.
- **Explicit block reasons:** When **Approve** or **Send** is disabled, display the exact missing field, stock shortfall, expired rate, or stale revision causing the block.
