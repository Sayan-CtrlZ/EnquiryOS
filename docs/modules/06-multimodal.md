# Module 06 — Bring Messages into One Inbox

*Status: Completed | Prerequisite: Module 05 | Target Schedule: Week 5*
*Reference: `EnquiryOS_PRD.pdf`, Page 8.*

---

## Goal

Connect real communication channels and multimodal parsers behind normalized channel adapters so every incoming text, voice note, email, and sample image lands in the exact same intake and review workflow.

---

## Channel Rollout Order

1. **Website Chat:** Test chat widget with scoped session conversation tokens; stream live processing status via **SSE**; support reconnecting from the last event ID without duplicating messages.
2. **Email:** Connect one test Gmail account via scoped OAuth; preserve sender, thread, and attachment IDs; strip quoted reply chains and signatures; ignore auto-replies and prevent reply loops.
3. **Voice & Calls:** Accept voice notes and authorized recordings; transcribe via **`faster-whisper`** (testing **English**, **Hindi**, and **Hinglish**); keep timestamps and original audio accessible to permitted staff; flag uncertain numbers for confirmation.
4. **Images & Fabric Samples:** Store reference images alongside their message; for physical samples record `sample_id`, photo, storage location, and staff notes; require human confirmation of fabric composition and GSM (photos alone cannot verify GSM/composition).
5. **WhatsApp:** Connect a business test number when available; verify inbound signatures, deduplicate `provider_message_id`, persist media before processing, and maintain a simulated adapter for local dev/demos.

---

## Outbound Delivery Outbox

- Queue approved outbound messages in a transactional `outbox` table recording `recipient`, `channel`, `idempotency_key`, and `provider_response`.
- Reconcile uncertain provider status before any retry.
- Maintain a manual send queue whenever a channel provider is offline or unavailable.

---

## Acceptance Test

- Send a voice note with an attached reference image, then forward the same request via email.
- System suggests a cross-channel ticket match; staff confirms the merge.
- Verify: **one** unified ticket containing all original media/attachments, the transcript, and **no double-counted quantity**.
- Also verify: a simulated transcription failure leaves the ticket open for manual staff review without losing the audio file.
