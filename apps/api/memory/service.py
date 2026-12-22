"""Tiered conversation memory service: facts, preferences, rolling summaries & retention."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from db.models import (
    Attachment,
    ConversationSummary,
    Customer,
    CustomerPreference,
    Document,
    DocumentChunk,
    DocumentVersion,
    FieldHistory,
    Message,
    Organisation,
    Ticket,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.config import Settings
from apps.api.enquiries.errors import NotFoundError
from apps.api.integrations.llm.prompts import EXTRACT_SYSTEM_PROMPT
from apps.api.memory.budget import (
    BudgetItem,
    PackedPromptBundle,
    pack_prompt_budget,
)
from apps.api.memory.redis_store import get_redis_store
from apps.api.memory.schemas import (
    ConversationExcerptMatch,
    ConversationSummaryRecord,
    CustomerPreferenceRecord,
    RetentionApplyResult,
    SupersededFactRecord,
    TicketMemorySnapshot,
    UpdateCustomerPreferenceRequest,
    UpsertCustomerPreferenceRequest,
)

_TOKEN_WORD_RE = re.compile(r"[A-Za-z0-9]{2,}")
_NEGATIVE_RULE_RE = re.compile(
    r"\b(?:never|must\s+not|cannot|can't|excluded|excluding|no\s+auto|prohibit|do\s+not|"
    r"under\s+\d+\s+pieces|subject\s+to\s+approval|only\s+via)\b",
    re.IGNORECASE,
)
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "please",
        "want",
        "need",
        "would",
        "could",
        "before",
        "about",
        "have",
        "your",
        "our",
        "you",
        "are",
        "can",
        "not",
        "pcs",
        "pieces",
        "units",
    }
)
_RELEVANCE_THRESHOLD = 0.12


def _keywords(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in _TOKEN_WORD_RE.findall(text)
        if tok.lower() not in _STOPWORDS
    }


def _score_relevance(query_kw: set[str], candidate_text: str) -> float:
    if not query_kw:
        return 0.0
    cand_kw = _keywords(candidate_text)
    if not cand_kw:
        return 0.0
    overlap = len(query_kw & cand_kw)
    if overlap == 0:
        return 0.0
    return round(min(1.0, overlap / max(2, min(len(query_kw), 6))), 4)


def _pref_to_record(pref: CustomerPreference) -> CustomerPreferenceRecord:
    return CustomerPreferenceRecord(
        id=pref.id,
        customer_id=pref.customer_id,
        pref_key=pref.pref_key,
        pref_value=pref.pref_value,
        confirmation_status=pref.confirmation_status,
        source_message_id=pref.source_message_id,
        revision=pref.revision,
        deleted_at=pref.deleted_at,
        created_at=pref.created_at,
        updated_at=pref.updated_at,
    )


def _summary_to_record(summary: ConversationSummary) -> ConversationSummaryRecord:
    superseded = [
        SupersededFactRecord.model_validate(item)
        for item in (summary.superseded_facts_json or [])
        if isinstance(item, dict)
    ]
    return ConversationSummaryRecord(
        id=summary.id,
        ticket_id=summary.ticket_id,
        summary_text=summary.summary_text,
        message_count_covered=summary.message_count_covered,
        first_message_id=summary.first_message_id,
        last_message_id=summary.last_message_id,
        cited_message_ids=list(summary.cited_message_ids_json or []),
        confirmed_facts=dict(summary.confirmed_facts_json or {}),
        superseded_facts=superseded,
        packed_input_tokens=summary.packed_input_tokens,
        full_history_tokens=summary.full_history_tokens,
        revision=summary.revision,
        updated_at=summary.updated_at,
    )


class MemoryService:
    """Manages customer preferences, bounded prompt compilation, rolling summaries & retention."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._redis = get_redis_store(settings)

    def list_customer_preferences(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> list[CustomerPreferenceRecord]:
        """Return active (non-deleted) remembered preferences scoped to org & customer."""
        bind_postgres_tenant_context(session, organisation_id)
        customer = session.get(Customer, customer_id)
        if customer is None or customer.organisation_id != organisation_id:
            raise NotFoundError(f"Customer {customer_id} not found.")

        rows = session.scalars(
            select(CustomerPreference)
            .where(
                CustomerPreference.organisation_id == organisation_id,
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.deleted_at.is_(None),
            )
            .order_by(CustomerPreference.pref_key)
        ).all()
        return [_pref_to_record(r) for r in rows]

    def upsert_customer_preference(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        customer_id: uuid.UUID,
        req: UpsertCustomerPreferenceRequest,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> CustomerPreferenceRecord:
        """Create or update a verified preference, superseding any old entry cleanly."""
        bind_postgres_tenant_context(session, organisation_id)
        customer = session.get(Customer, customer_id)
        if customer is None or customer.organisation_id != organisation_id:
            raise NotFoundError(f"Customer {customer_id} not found.")

        norm_key = req.pref_key.strip().lower().replace(" ", "_")
        existing = session.scalar(
            select(CustomerPreference).where(
                CustomerPreference.organisation_id == organisation_id,
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.pref_key == norm_key,
            )
        )
        old_val = existing.pref_value if existing and existing.deleted_at is None else None
        if existing is None:
            existing = CustomerPreference(
                organisation_id=organisation_id,
                customer_id=customer_id,
                pref_key=norm_key,
                pref_value=req.pref_value.strip(),
                confirmation_status=req.confirmation_status,
                source_message_id=req.source_message_id,
                updated_by_user_id=principal.user_id if principal else None,
                revision=1,
            )
            session.add(existing)
        else:
            existing.pref_value = req.pref_value.strip()
            existing.confirmation_status = req.confirmation_status
            if req.source_message_id is not None:
                existing.source_message_id = req.source_message_id
            existing.updated_by_user_id = principal.user_id if principal else None
            existing.deleted_at = None
            existing.revision += 1

        session.flush()
        self._redis.invalidate_customer(organisation_id, customer_id)
        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=principal.user_id if principal else None,
            actor_role=principal.role if principal else "worker",
            actor_type="human" if principal else "worker",
            event_type="customer_preference.upserted",
            resource_type="customer_preference",
            resource_id=str(existing.id),
            correlation_id=correlation_id,
            diff_summary={
                "customer_id": str(customer_id),
                "pref_key": norm_key,
                "old_value": old_val,
                "new_value": existing.pref_value,
                "revision": existing.revision,
            },
        )
        session.commit()
        session.refresh(existing)
        return _pref_to_record(existing)

    def update_customer_preference(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        customer_id: uuid.UUID,
        pref_id: uuid.UUID,
        req: UpdateCustomerPreferenceRequest,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> CustomerPreferenceRecord:
        """Correct an active remembered preference in place."""
        bind_postgres_tenant_context(session, organisation_id)
        pref = session.scalar(
            select(CustomerPreference).where(
                CustomerPreference.id == pref_id,
                CustomerPreference.organisation_id == organisation_id,
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.deleted_at.is_(None),
            )
        )
        if pref is None:
            raise NotFoundError(f"Customer preference {pref_id} not found.")

        old_val = pref.pref_value
        pref.pref_value = req.pref_value.strip()
        pref.confirmation_status = req.confirmation_status
        pref.updated_by_user_id = principal.user_id if principal else None
        pref.revision += 1

        self._redis.invalidate_customer(organisation_id, customer_id)
        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=principal.user_id if principal else None,
            actor_role=principal.role if principal else "worker",
            actor_type="human" if principal else "worker",
            event_type="customer_preference.updated",
            resource_type="customer_preference",
            resource_id=str(pref.id),
            correlation_id=correlation_id,
            diff_summary={
                "customer_id": str(customer_id),
                "pref_key": pref.pref_key,
                "old_value": old_val,
                "new_value": pref.pref_value,
                "revision": pref.revision,
            },
        )
        session.commit()
        session.refresh(pref)
        return _pref_to_record(pref)

    def delete_customer_preference(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        customer_id: uuid.UUID,
        pref_id: uuid.UUID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Remove a customer preference and purge caches so it never resurfaces."""
        bind_postgres_tenant_context(session, organisation_id)
        pref = session.scalar(
            select(CustomerPreference).where(
                CustomerPreference.id == pref_id,
                CustomerPreference.organisation_id == organisation_id,
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.deleted_at.is_(None),
            )
        )
        if pref is None:
            raise NotFoundError(f"Customer preference {pref_id} not found.")

        pref.deleted_at = datetime.now(UTC)
        pref.confirmation_status = "deleted"
        pref.updated_by_user_id = principal.user_id if principal else None
        pref.revision += 1

        self._redis.invalidate_customer(organisation_id, customer_id)
        for t in session.scalars(
            select(Ticket).where(
                Ticket.organisation_id == organisation_id,
                Ticket.customer_id == customer_id,
            )
        ).all():
            self._redis.invalidate_ticket(organisation_id, t.id)

        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=principal.user_id if principal else None,
            actor_role=principal.role if principal else "worker",
            actor_type="human" if principal else "worker",
            event_type="customer_preference.deleted",
            resource_type="customer_preference",
            resource_id=str(pref.id),
            correlation_id=correlation_id,
            diff_summary={
                "customer_id": str(customer_id),
                "pref_key": pref.pref_key,
                "revision": pref.revision,
            },
        )
        session.commit()

    def retrieve_relevant_conversation_excerpts(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID,
        query_text: str,
        exclude_message_ids: set[uuid.UUID] | None = None,
        top_k: int = 3,
    ) -> list[ConversationExcerptMatch]:
        """Retrieve authorized, non-redacted historical excerpts strictly within one ticket."""
        bind_postgres_tenant_context(session, organisation_id)
        query_kw = _keywords(query_text)
        if not query_kw:
            return []

        msgs = session.scalars(
            select(Message)
            .where(
                Message.organisation_id == organisation_id,
                Message.ticket_id == ticket_id,
                Message.is_redacted.is_(False),
            )
            .order_by(Message.created_at)
        ).all()

        scored: list[ConversationExcerptMatch] = []
        for msg in msgs:
            if exclude_message_ids and msg.id in exclude_message_ids:
                continue
            score = _score_relevance(query_kw, msg.raw_text)
            if score >= _RELEVANCE_THRESHOLD:
                scored.append(
                    ConversationExcerptMatch(
                        message_id=msg.id,
                        relevance_score=score,
                        excerpt=msg.raw_text.strip()[:280],
                        created_at=msg.created_at,
                    )
                )

        scored.sort(key=lambda m: (-m.relevance_score, m.created_at))
        return scored[:top_k]

    def compile_ticket_context(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID,
        instructions_text: str = EXTRACT_SYSTEM_PROMPT,
        query_text: str | None = None,
        recent_verbatim_count: int = 5,
    ) -> tuple[PackedPromptBundle, TicketMemorySnapshot, list[str]]:
        """Build 4k bounded context, filter noise docs, and persist summary."""
        bind_postgres_tenant_context(session, organisation_id)
        ticket = session.scalar(
            select(Ticket).where(
                Ticket.id == ticket_id,
                Ticket.organisation_id == organisation_id,
            )
        )
        if ticket is None:
            raise NotFoundError(f"Ticket {ticket_id} not found.")

        messages = session.scalars(
            select(Message)
            .where(
                Message.organisation_id == organisation_id,
                Message.ticket_id == ticket.id,
                Message.is_redacted.is_(False),
            )
            .order_by(Message.created_at)
        ).all()

        history_rows = session.scalars(
            select(FieldHistory)
            .where(
                FieldHistory.organisation_id == organisation_id,
                FieldHistory.ticket_id == ticket.id,
                FieldHistory.confirmation_status != "ambiguous",
            )
            .order_by(FieldHistory.created_at)
        ).all()

        preferences: list[CustomerPreference] = []
        if ticket.customer_id is not None:
            preferences = list(
                session.scalars(
                    select(CustomerPreference)
                    .where(
                        CustomerPreference.organisation_id == organisation_id,
                        CustomerPreference.customer_id == ticket.customer_id,
                        CustomerPreference.deleted_at.is_(None),
                    )
                    .order_by(CustomerPreference.pref_key)
                ).all()
            )

        # Build explicit superseded corrections log (latest explicit edit supersedes older ones)
        superseded: list[SupersededFactRecord] = []
        for fh in history_rows:
            if fh.old_value is not None and fh.old_value != fh.new_value:
                superseded.append(
                    SupersededFactRecord(
                        field_name=fh.field_name,
                        old_value=fh.old_value,
                        new_value=fh.new_value,
                        source_message_id=(
                            str(fh.source_message_id) if fh.source_message_id else None
                        ),
                        revision=ticket.revision,
                        reason=fh.reason,
                    )
                )

        confirmed_facts: dict[str, Any] = {
            "ticket_id": str(ticket.id),
            "ticket_revision": ticket.revision,
            "stage": ticket.stage,
            "product": ticket.product,
            "colour": ticket.colour,
            "material": ticket.material,
            "gsm": ticket.gsm,
            "requested_total_units": ticket.requested_total_units,
            "quantities_by_size": ticket.quantities_by_size,
            "printing_choice": ticket.printing_choice,
            "destination": ticket.destination,
            "deadline_date": str(ticket.deadline_date) if ticket.deadline_date else None,
            "buyer_timezone": ticket.buyer_timezone,
        }

        state_items: list[BudgetItem] = [
            BudgetItem(
                key="ticket_rev",
                text=f"Ticket {str(ticket.id)[:8]} rev=v{ticket.revision} stage={ticket.stage}",
                is_critical=True,
                priority=100,
            ),
            BudgetItem(
                key="product_spec",
                text=(
                    f"Confirmed garment: product={ticket.product or 'unset'}, "
                    f"colour={ticket.colour or 'unset'}, material={ticket.material or 'unset'}, "
                    f"gsm={ticket.gsm or 'unset'}, printing={ticket.printing_choice or 'unset'}"
                ),
                is_critical=True,
                priority=95,
            ),
            BudgetItem(
                key="quantities",
                text=(
                    f"CRITICAL CONSTRAINT — Confirmed quantity: "
                    f"requested_total_units={ticket.requested_total_units}, "
                    f"quantities_by_size={ticket.quantities_by_size}"
                ),
                is_critical=True,
                priority=100,
            ),
            BudgetItem(
                key="delivery",
                text=(
                    f"CRITICAL CONSTRAINT — Delivery: destination={ticket.destination or 'unset'}, "
                    f"deadline_date={ticket.deadline_date or 'unset'}, tz={ticket.buyer_timezone}"
                ),
                is_critical=True,
                priority=95,
            ),
        ]

        if superseded:
            latest_corr = superseded[-1]
            state_items.append(
                BudgetItem(
                    key="latest_correction",
                    text=(
                        f"SUPERSEDED PRIOR VALUE: {latest_corr.field_name} changed from "
                        f"{latest_corr.old_value} to {latest_corr.new_value} "
                        f"(msg:{(latest_corr.source_message_id or '')[:8]}). Ignore older values."
                    ),
                    is_critical=True,
                    priority=98,
                )
            )

        for pref in preferences:
            state_items.append(
                BudgetItem(
                    key=f"pref_{pref.pref_key}",
                    text=(
                        f"Customer preference ({pref.confirmation_status}): "
                        f"{pref.pref_key}={pref.pref_value}"
                    ),
                    is_critical=False,
                    priority=70,
                )
            )

        if ticket.notes:
            state_items.append(
                BudgetItem(
                    key="notes",
                    text=f"Notes: {ticket.notes}",
                    is_critical=False,
                    priority=20,
                )
            )

        # Split messages into covered summary turns + recent verbatim window
        recent_slice = messages[-recent_verbatim_count:] if messages else []
        recent_ids = {m.id for m in recent_slice}
        older_slice = (
            messages[:-recent_verbatim_count]
            if len(messages) > recent_verbatim_count
            else []
        )

        cited_ids: list[str] = [str(m.id) for m in recent_slice]
        summary_lines: list[str] = []
        if older_slice:
            key_older_refs = [f"msg:{str(m.id)[:8]}" for m in (older_slice[0], older_slice[-1])]
            cited_ids = [str(older_slice[0].id), str(older_slice[-1].id), *cited_ids]
            summary_lines.append(
                f"Rolling summary ({len(messages)} total messages; "
                f"{len(older_slice)} earlier turns "
                f"[{', '.join(key_older_refs)}]): Latest confirmed state has "
                f"product={ticket.product or 'unset'}, "
                f"total_units={ticket.requested_total_units or 'unset'}, "
                f"sizes={ticket.quantities_by_size or {}}, "
                f"deadline={ticket.deadline_date or 'unset'}, "
                f"destination={ticket.destination or 'unset'}."
            )
            if superseded:
                corr_notes = [
                    (
                        f"{s.field_name}: {s.old_value} -> {s.new_value} "
                        f"(msg:{(s.source_message_id or '')[:8]})"
                    )
                    for s in superseded[-3:]
                ]
                summary_lines.append(f"Superseded history: {'; '.join(corr_notes)}.")
        elif messages:
            summary_lines.append(
                f"Active thread ({len(messages)} message(s) [msg:{str(messages[-1].id)[:8]}]): "
                f"product={ticket.product or 'unset'}, "
                f"total_units={ticket.requested_total_units or 'unset'}."
            )
        else:
            summary_lines.append("No active non-redacted messages in thread.")

        rolling_summary_text = "\n".join(summary_lines)
        recent_formatted = [
            (
                str(m.id),
                f"[msg:{str(m.id)[:8]} | {m.direction}] {m.raw_text.strip()}",
            )
            for m in recent_slice
        ]

        # Build query keywords for relevance filtering of uploaded documents & historical excerpts
        anchor_text = " ".join(
            filter(
                None,
                [
                    query_text,
                    ticket.product,
                    ticket.colour,
                    ticket.material,
                    ticket.destination,
                    recent_slice[-1].raw_text if recent_slice else "",
                ],
            )
        )
        anchor_kw = _keywords(anchor_text)

        evidence_items: list[BudgetItem] = []
        valid_evidence_ids: list[str] = []
        filtered_irrelevant: list[str] = []
        full_unfiltered_doc_chunks: list[str] = []

        # Ticket attachments relevance screening
        attachments = session.scalars(
            select(Attachment).where(
                Attachment.organisation_id == organisation_id,
                Attachment.ticket_id == ticket.id,
            )
        ).all()
        for att in attachments:
            att_text = " ".join(
                filter(
                    None,
                    [att.filename, att.transcript_text, att.staff_notes],
                )
            ).strip()
            if not att_text:
                continue
            full_unfiltered_doc_chunks.append(att_text)
            score = _score_relevance(anchor_kw, att_text)
            if score < _RELEVANCE_THRESHOLD:
                filtered_irrelevant.append(
                    f"attachment:{att.filename} (irrelevant score={score:.2f})"
                )
                continue
            ev_id = f"att:{att.id}"
            valid_evidence_ids.append(ev_id)
            is_neg = bool(_NEGATIVE_RULE_RE.search(att_text))
            evidence_items.append(
                BudgetItem(
                    key=ev_id,
                    text=f"[Attachment {att.filename} | score={score:.2f}] {att_text[:450]}",
                    is_critical=is_neg,
                    priority=90 if is_neg else int(score * 80),
                )
            )

        # Active tenant documents relevance screening (strictly org-scoped; drops unrelated noise)
        active_versions = session.execute(
            select(Document, DocumentVersion)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(
                Document.organisation_id == organisation_id,
                DocumentVersion.organisation_id == organisation_id,
                DocumentVersion.is_active.is_(True),
                DocumentVersion.status == "ready",
            )
        ).all()
        version_ids = [ver.id for _, ver in active_versions]
        chunks_by_ver: dict[uuid.UUID, list[DocumentChunk]] = {}
        if version_ids:
            for ch in session.scalars(
                select(DocumentChunk)
                .where(
                    DocumentChunk.organisation_id == organisation_id,
                    DocumentChunk.version_id.in_(version_ids),
                )
                .order_by(DocumentChunk.chunk_index)
            ).all():
                bucket = chunks_by_ver.setdefault(ch.version_id, [])
                if len(bucket) < 6:
                    bucket.append(ch)

        for doc, ver in active_versions:
            chunks = chunks_by_ver.get(ver.id, [])
            if not chunks:
                continue
            doc_combined = f"{doc.title} " + " ".join(c.content for c in chunks)
            full_unfiltered_doc_chunks.append(doc_combined)
            doc_score = _score_relevance(anchor_kw, doc_combined)
            if doc_score < _RELEVANCE_THRESHOLD:
                filtered_irrelevant.append(
                    f"doc:{doc.title} v{ver.version_number} (irrelevant score={doc_score:.2f})"
                )
                continue
            for chunk in chunks:
                c_score = _score_relevance(anchor_kw, f"{doc.title} {chunk.content}")
                if c_score < _RELEVANCE_THRESHOLD and not _NEGATIVE_RULE_RE.search(chunk.content):
                    continue
                ev_id = f"doc:{doc.id}:c:{chunk.id}"
                valid_evidence_ids.append(ev_id)
                is_neg = bool(_NEGATIVE_RULE_RE.search(chunk.content))
                evidence_items.append(
                    BudgetItem(
                        key=ev_id,
                        text=(
                            f"[Doc {doc.title} v{ver.version_number} {chunk.section_id}] "
                            f"{chunk.content.strip()[:420]}"
                        ),
                        is_critical=is_neg,
                        priority=85 if is_neg else int(max(doc_score, c_score) * 70),
                    )
                )

        # Older historical message excerpts inside same ticket
        excerpts = self.retrieve_relevant_conversation_excerpts(
            session,
            organisation_id=organisation_id,
            ticket_id=ticket.id,
            query_text=anchor_text,
            exclude_message_ids=recent_ids,
            top_k=3,
        )
        for ex in excerpts:
            ev_id = f"msg:{ex.message_id}"
            valid_evidence_ids.append(ev_id)
            evidence_items.append(
                BudgetItem(
                    key=ev_id,
                    text=f"[Historical excerpt msg:{str(ex.message_id)[:8]}] {ex.excerpt}",
                    is_critical=False,
                    priority=60,
                )
            )

        full_raw_history = "\n".join(
            [
                *[f"[{m.direction}] {m.raw_text}" for m in messages],
                *full_unfiltered_doc_chunks,
            ]
        )

        bundle = pack_prompt_budget(
            instructions_text=instructions_text,
            state_items=state_items,
            rolling_summary_text=rolling_summary_text,
            recent_messages=recent_formatted,
            evidence_items=evidence_items,
            full_history_raw_text=full_raw_history,
        )

        # Upsert durable ConversationSummary row
        summary_row = session.scalar(
            select(ConversationSummary).where(
                ConversationSummary.organisation_id == organisation_id,
                ConversationSummary.ticket_id == ticket.id,
            )
        )
        superseded_dicts = [s.model_dump() for s in superseded]
        if summary_row is None:
            summary_row = ConversationSummary(
                organisation_id=organisation_id,
                ticket_id=ticket.id,
                summary_text=rolling_summary_text,
                message_count_covered=len(messages),
                first_message_id=messages[0].id if messages else None,
                last_message_id=messages[-1].id if messages else None,
                cited_message_ids_json=cited_ids,
                confirmed_facts_json=confirmed_facts,
                superseded_facts_json=superseded_dicts,
                packed_input_tokens=bundle.allocation.total_used,
                full_history_tokens=bundle.allocation.full_history_tokens,
                revision=1,
            )
            session.add(summary_row)
        else:
            summary_row.summary_text = rolling_summary_text
            summary_row.message_count_covered = len(messages)
            summary_row.first_message_id = messages[0].id if messages else None
            summary_row.last_message_id = messages[-1].id if messages else None
            summary_row.cited_message_ids_json = cited_ids
            summary_row.confirmed_facts_json = confirmed_facts
            summary_row.superseded_facts_json = superseded_dicts
            summary_row.packed_input_tokens = bundle.allocation.total_used
            summary_row.full_history_tokens = bundle.allocation.full_history_tokens
            summary_row.revision += 1

        session.flush()
        self._redis.set_cache_entry(
            organisation_id,
            "ticket",
            f"{ticket.id}:summary",
            {
                "revision": summary_row.revision,
                "packed_input_tokens": summary_row.packed_input_tokens,
                "full_history_tokens": summary_row.full_history_tokens,
                "confirmed_facts": confirmed_facts,
            },
            ttl_seconds=300,
        )

        snapshot = TicketMemorySnapshot(
            ticket_id=ticket.id,
            customer_id=ticket.customer_id,
            isolated_from_other_orders=True,
            redis_backend=self._redis.backend_name,
            summary=_summary_to_record(summary_row),
            preferences=[_pref_to_record(p) for p in preferences],
            budget=bundle.allocation,
            relevant_excerpts=excerpts,
            filtered_irrelevant_sources=filtered_irrelevant,
            packed_prompt_preview={
                "instructions_tokens": str(bundle.allocation.instructions_used),
                "state": bundle.state_text,
                "messages": bundle.messages_text,
                "evidence": bundle.evidence_text,
            },
        )
        return bundle, snapshot, valid_evidence_ids

    def get_ticket_memory_snapshot(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID,
    ) -> TicketMemorySnapshot:
        """Compute and return the up-to-date tiered memory snapshot for a ticket."""
        _, snapshot, _ = self.compile_ticket_context(
            session,
            organisation_id=organisation_id,
            ticket_id=ticket_id,
        )
        session.commit()
        return snapshot

    def apply_retention_policy(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket_id: uuid.UUID,
        retention_days_override: int | None = None,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> RetentionApplyResult:
        """Enforce tenant message retention rules and purge invalidated caches."""
        bind_postgres_tenant_context(session, organisation_id)
        ticket = session.scalar(
            select(Ticket).where(
                Ticket.id == ticket_id,
                Ticket.organisation_id == organisation_id,
            )
        )
        if ticket is None:
            raise NotFoundError(f"Ticket {ticket_id} not found.")

        org = session.get(Organisation, organisation_id)
        retention_days = (
            retention_days_override
            if retention_days_override is not None
            else (org.retention_days if org is not None else 365)
        )
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)

        expired = session.scalars(
            select(Message).where(
                Message.organisation_id == organisation_id,
                Message.ticket_id == ticket_id,
                Message.is_redacted.is_(False),
                Message.created_at <= cutoff,
            )
        ).all()

        redacted_count = 0
        for msg in expired:
            msg.is_redacted = True
            msg.retention_expires_at = cutoff
            redacted_count += 1

        purged_keys = self._redis.invalidate_ticket(organisation_id, ticket_id)
        if ticket.customer_id is not None:
            purged_keys += self._redis.invalidate_customer(organisation_id, ticket.customer_id)

        # Recompile rolling summary excluding newly redacted messages
        self.compile_ticket_context(
            session,
            organisation_id=organisation_id,
            ticket_id=ticket_id,
        )

        record_audit_event(
            session,
            organisation_id=organisation_id,
            actor_user_id=principal.user_id if principal else None,
            actor_role=principal.role if principal else "worker",
            actor_type="human" if principal else "worker",
            event_type="memory.retention_applied",
            resource_type="ticket",
            resource_id=str(ticket_id),
            ticket_id=ticket_id,
            correlation_id=correlation_id,
            diff_summary={
                "retention_days": retention_days,
                "redacted_messages": redacted_count,
                "purged_cache_keys": purged_keys,
            },
        )
        session.commit()
        return RetentionApplyResult(
            ticket_id=ticket_id,
            retention_days=retention_days,
            redacted_messages=redacted_count,
            purged_cache_keys=purged_keys,
            cutoff_at=cutoff,
        )
