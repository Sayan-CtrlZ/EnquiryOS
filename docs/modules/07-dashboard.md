# Module 07 — Give Staff a Daily Workspace

*Status: Not Started | Prerequisite: Module 06 | Target Schedule: Week 6*
*Reference: `EnquiryOS_PRD.pdf`, Page 9.*

---

## Goal

Deliver a polished, keyboard-accessible, responsive staff web workspace (`apps/web`) answering: *Which buyers are waiting? Who owns each enquiry? What should happen next?*

---

## Required Screens

1. **Overview:** Ticket counts for `New`, `Waiting`, `Overdue`, `Awaiting Approval`, and `Closed`; filters by assignee, channel, and date; clicking any metric opens the filtered queue.
2. **Inbox & Customers:** Conversation list, active multimodal thread, and right-hand details panel displaying linked contacts, original source messages, attachments, `field_history` corrections, and previous enquiries; authorized reps can undo a mistaken merge.
3. **Enquiry Pipeline:** Searchable table + stage view showing owner, age, deadline, next action, and reason; rejects invalid stage transitions with clear explanations; status indicators never rely on color alone.
4. **Products & Quotes:** Catalogue CSV import with pre-commit validation preview, quantity price breaks, rate history, stock snapshot timestamps, side-by-side draft revision diff, PDF preview, and approval/rejection workflow.
5. **Knowledge & Settings:** Document versions, ingestion errors, click-to-view source excerpts, staff role management, connector health, and admin settings for required quote fields, approval rules, and reminder intervals.

---

## Follow-Up Automation

- Default reminder `2` business days after a quote is sent, computed using the organisation's timezone and working calendar.
- Automatically pause/cancel reminders when the buyer replies, opts out, or the ticket closes.
- Generate a suggested follow-up reply for staff review—**do not auto-send reminders in the pilot**.

---

## Acceptance Test

- A sales rep filters overdue quotes, opens a ticket, schedules a reminder, and receives a buyer reply before the due time.
- Verify the pending reminder cancels automatically and the dashboard updates.
- Verify keyboard navigation, phone-width responsive layout, empty states, loading states, and error retry states across screens.
