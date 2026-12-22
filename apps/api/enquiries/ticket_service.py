"""Persistent ticket intake, idempotent deduplication, field history, and lifecycle service."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, cast

from db.models import (
    Attachment,
    Customer,
    FieldHistory,
    Membership,
    Message,
    Organisation,
    OutboxMessage,
    Quote,
    Ticket,
    User,
    WorkspaceFile,
)
from db.seed import DEFAULT_ORGANISATION_ID, DEFAULT_SALES_REP_ID
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.auth.worker import ScopedToolRunner, WorkerContext
from apps.api.config import Settings
from apps.api.enquiries.deadline import get_zoneinfo, resolve_deadline
from apps.api.enquiries.decision import evaluate_enquiry_fields, finalize_decision
from apps.api.enquiries.errors import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from apps.api.enquiries.schemas import (
    EvidenceSpan,
    ExtractedEnquiryFields,
    ValidationIssue,
)
from apps.api.enquiries.ticket_schemas import (
    AttachmentSummary,
    FieldHistoryRecord,
    IngestMessageRequest,
    IngestMessageResponse,
    MessageRecord,
    PersistedQuoteLine,
    PersistedQuoteSummary,
    TicketDetailResponse,
    TicketListItem,
    TicketPatchRequest,
    TicketStage,
)
from apps.api.integrations.channels.media import MediaAttachmentService
from apps.api.integrations.llm.gateway import build_llm_adapter
from apps.api.integrations.llm.schemas import ModelGatewayError
from apps.api.integrations.outbox import OutboxService, outbox_to_summary
from apps.api.memory.service import MemoryService
from apps.api.quotes.calculator import calculate_draft_quote
from apps.api.quotes.repository import load_catalog_from_db
from apps.api.quotes.schemas import QuoteExclusions
from apps.api.workflow.graph import list_workflow_runs_for_ticket, run_enquiry_workflow
from apps.api.workspace.reminders import (
    cancel_active_reminders_for_ticket,
    detect_reminder_opt_out,
    list_reminders_for_ticket,
    reminder_to_record,
)

_TRACKED_FIELDS: tuple[str, ...] = (
    "product",
    "colour",
    "material",
    "gsm",
    "requested_total_units",
    "quantities_by_size",
    "printing_choice",
    "destination",
    "deadline_raw",
    "deadline_date",
    "notes",
)

_QUOTE_INVALIDATING_FIELDS: frozenset[str] = frozenset(
    {
        "product",
        "colour",
        "material",
        "gsm",
        "requested_total_units",
        "quantities_by_size",
        "printing_choice",
        "destination",
        "deadline_date",
    }
)

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"new", "clarifying", "ready", "closed"},
    "clarifying": {"clarifying", "ready", "closed"},
    "ready": {"clarifying", "ready", "in_review", "closed"},
    "in_review": {"clarifying", "ready", "in_review", "approved", "closed"},
    "approved": {"clarifying", "ready", "approved", "sent", "closed"},
    "sent": {"sent", "closed"},
    "closed": {"closed", "clarifying", "ready"},
}


def _serialize_history_value(value: Any) -> Any:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _ticket_to_fields(ticket: Ticket) -> ExtractedEnquiryFields:
    return ExtractedEnquiryFields(
        product=ticket.product,
        colour=ticket.colour,
        material=ticket.material,
        gsm=ticket.gsm,
        requested_total_units=ticket.requested_total_units,
        quantities_by_size=dict(ticket.quantities_by_size) if ticket.quantities_by_size else None,
        printing_choice=ticket.printing_choice,
        destination=ticket.destination,
        deadline_raw=ticket.deadline_raw,
        deadline_date=ticket.deadline_date,
        notes=ticket.notes,
    )


def _apply_fields_to_ticket(ticket: Ticket, fields: ExtractedEnquiryFields) -> None:
    ticket.product = fields.product
    ticket.colour = fields.colour
    ticket.material = fields.material
    ticket.gsm = fields.gsm
    ticket.requested_total_units = fields.requested_total_units
    ticket.quantities_by_size = (
        dict(fields.quantities_by_size) if fields.quantities_by_size else None
    )
    ticket.printing_choice = fields.printing_choice
    ticket.destination = fields.destination
    ticket.deadline_raw = fields.deadline_raw
    ticket.deadline_date = fields.deadline_date
    ticket.notes = fields.notes
    if fields.deadline_date is not None:
        ticket.due_date = fields.deadline_date


def _merge_delta_fields(
    base: ExtractedEnquiryFields,
    delta: ExtractedEnquiryFields,
) -> ExtractedEnquiryFields:
    merged: dict[str, Any] = base.model_dump()
    for key, val in delta.model_dump().items():
        if val is not None:
            merged[key] = val
    return ExtractedEnquiryFields.model_validate(merged)


def _format_prior_context(ticket: Ticket) -> str:
    fields = _ticket_to_fields(ticket)
    parts: list[str] = []
    for key in _TRACKED_FIELDS:
        val = getattr(fields, key)
        if val is not None:
            parts.append(f"{key}={val}")
    return "Existing ticket confirmed fields: " + ", ".join(parts) if parts else ""


def _attachment_to_summary(att: Attachment) -> AttachmentSummary:
    return AttachmentSummary(
        id=att.id,
        ticket_id=att.ticket_id,
        message_id=att.message_id,
        media_type=att.media_type,
        filename=att.filename,
        content_type=att.content_type,
        byte_size=att.byte_size,
        sha256=att.sha256,
        transcription_status=att.transcription_status,
        transcript_text=att.transcript_text,
        transcript_language=att.transcript_language,
        transcript_segments=att.transcript_segments,
        uncertain_numbers=att.uncertain_numbers,
        transcription_error=att.transcription_error,
        sample_id=att.sample_id,
        storage_location=att.storage_location,
        staff_notes=att.staff_notes,
        confirmation_required=att.confirmation_required,
        gsm_confirmed=att.gsm_confirmed,
        composition_confirmed=att.composition_confirmed,
        confirmed_at=att.confirmed_at,
        created_at=att.created_at,
    )


def _quote_to_summary(quote: Quote, outbox: OutboxMessage | None = None) -> PersistedQuoteSummary:
    return PersistedQuoteSummary(
        id=quote.id,
        ticket_id=quote.ticket_id,
        ticket_revision=quote.ticket_revision,
        quote_revision=quote.quote_revision,
        status=quote.status,
        matched_sku=quote.matched_sku,
        goods_subtotal=quote.goods_subtotal,
        discount_total=quote.discount_total,
        currency=quote.currency,
        exclusions=QuoteExclusions(
            freight=quote.freight_status,
            tax=quote.tax_status,
            delivery=quote.delivery_status,
        ),
        stock_checked_at=quote.stock_checked_at,
        pdf_ready=bool(quote.pdf_object_key),
        approval_snapshot_hash=quote.approval_snapshot_hash,
        approved_recipient=quote.approved_recipient,
        terms_summary=quote.terms_summary,
        is_valid=quote.is_valid,
        invalidation_reason=quote.invalidation_reason,
        approved_by=quote.approved_by,
        approved_at=quote.approved_at,
        rejection_reason=quote.rejection_reason,
        sent_at=quote.sent_at,
        delivery_channel=quote.delivery_channel,
        delivery_simulation_id=quote.delivery_simulation_id,
        outbox_id=outbox.id if outbox is not None else None,
        outbox_status=outbox.status if outbox is not None else None,
        created_at=quote.created_at,
        lines=[
            PersistedQuoteLine(
                id=line.id,
                sku=line.sku,
                size=line.size,
                quantity=line.quantity,
                available_units=line.available_units,
                shortfall_units=line.shortfall_units,
                unit_rate=line.unit_rate,
                line_total=line.line_total,
                currency=line.currency,
                rate_version=line.rate_version,
            )
            for line in quote.lines
        ],
    )


class TicketService:
    """Domain service for persistent enquiries, deduplication, history, and lifecycle rules."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _get_or_create_customer(
        self,
        session: Session,
        organisation_id: uuid.UUID,
        channel: str,
        external_id: str,
        sender_name: str | None,
        sender_phone: str | None,
    ) -> Customer:
        customer = session.scalar(
            select(Customer).where(
                Customer.organisation_id == organisation_id,
                Customer.channel == channel,
                Customer.external_id == external_id,
            )
        )
        if customer is None:
            customer = Customer(
                organisation_id=organisation_id,
                channel=channel,
                external_id=external_id,
                display_name=sender_name,
                phone=sender_phone,
            )
            session.add(customer)
            session.flush()
        else:
            if sender_name and not customer.display_name:
                customer.display_name = sender_name
            if sender_phone and not customer.phone:
                customer.phone = sender_phone
        return customer

    def _find_cross_channel_suggestion(
        self,
        session: Session,
        organisation_id: uuid.UUID,
        new_ticket_id: uuid.UUID,
        customer: Customer,
        product: str | None,
    ) -> tuple[uuid.UUID | None, str | None]:
        """Suggest possible cross-channel matches without auto-merging."""
        candidates = session.scalars(
            select(Ticket)
            .where(
                Ticket.organisation_id == organisation_id,
                Ticket.id != new_ticket_id,
                Ticket.stage != "closed",
            )
            .order_by(desc(Ticket.updated_at))
            .limit(20)
        ).all()

        for candidate in candidates:
            cand_customer = (
                session.get(Customer, candidate.customer_id) if candidate.customer_id else None
            )
            if cand_customer is None:
                continue

            if (
                customer.display_name
                and cand_customer.display_name
                and customer.display_name.strip().lower()
                == cand_customer.display_name.strip().lower()
            ):
                return (
                    candidate.id,
                    f"Buyer name '{customer.display_name}' matches open ticket "
                    f"{str(candidate.id)[:8]}; review and confirm before merging.",
                )
            if customer.phone and cand_customer.phone and customer.phone == cand_customer.phone:
                return (
                    candidate.id,
                    f"Phone '{customer.phone}' matches open ticket {str(candidate.id)[:8]}; "
                    "review and confirm before merging.",
                )
            if (
                product
                and candidate.product
                and product.lower() == candidate.product.lower()
                and customer.external_id == cand_customer.external_id
                and customer.channel != cand_customer.channel
            ):
                return (
                    candidate.id,
                    f"External ID '{customer.external_id}' and product '{product}' match open "
                    f"cross-channel ticket {str(candidate.id)[:8]}.",
                )
            new_ticket = session.get(Ticket, new_ticket_id)
            if (
                new_ticket is not None
                and customer.channel != cand_customer.channel
                and candidate.product
                and new_ticket.product
                and candidate.product.lower() == new_ticket.product.lower()
                and candidate.requested_total_units is not None
                and candidate.requested_total_units == new_ticket.requested_total_units
                and (
                    (
                        candidate.destination
                        and new_ticket.destination
                        and candidate.destination.lower() == new_ticket.destination.lower()
                    )
                    or (
                        candidate.colour
                        and new_ticket.colour
                        and candidate.colour.lower() == new_ticket.colour.lower()
                    )
                )
            ):
                return (
                    candidate.id,
                    f"Forwarded/cross-channel request matches open {cand_customer.channel} "
                    f"ticket {str(candidate.id)[:8]} ({candidate.product}, "
                    f"{candidate.requested_total_units} pcs); confirm to merge without "
                    "double-counting quantity.",
                )
        return None, None

    def _invalidate_active_quotes(
        self,
        session: Session,
        ticket: Ticket,
        reason: str,
    ) -> bool:
        quotes = session.scalars(
            select(Quote).where(
                Quote.organisation_id == ticket.organisation_id,
                Quote.ticket_id == ticket.id,
                Quote.is_valid.is_(True),
            )
        ).all()
        if not quotes:
            return False
        for quote in quotes:
            quote.is_valid = False
            quote.status = "invalidated"
            quote.invalidation_reason = reason
        return True

    def _resolve_default_owner_id(
        self,
        session: Session,
        organisation_id: uuid.UUID,
        principal: AuthPrincipal | None,
    ) -> uuid.UUID | None:
        if principal is not None and principal.role == "sales_rep":
            return principal.user_id
        rep_user_id = session.scalar(
            select(Membership.user_id)
            .join(User, User.id == Membership.user_id)
            .where(
                Membership.organisation_id == organisation_id,
                Membership.role == "sales_rep",
                Membership.is_active.is_(True),
                User.is_active.is_(True),
            )
            .order_by(Membership.created_at)
            .limit(1)
        )
        if rep_user_id is not None:
            return rep_user_id
        if principal is not None:
            return principal.user_id
        if organisation_id == DEFAULT_ORGANISATION_ID:
            return DEFAULT_SALES_REP_ID
        return None

    def _evaluate_ticket_readiness(
        self,
        session: Session,
        ticket: Ticket,
        raw_text: str,
        warnings: list[str] | None = None,
        *,
        worker_runner: ScopedToolRunner | None = None,
    ) -> tuple[list[ValidationIssue], str | None, bool]:
        fields = _ticket_to_fields(ticket)
        org = session.get(Organisation, ticket.organisation_id)
        org_req = org.required_fields_json if org is not None else None
        missing_fields, field_issues = evaluate_enquiry_fields(
            fields,
            raw_message=raw_text,
            extraction_warnings=warnings,
            required_fields=org_req,
        )
        if worker_runner is not None:
            catalog_rows = worker_runner.check_stock_and_rates(
                session,
                target_organisation_id=ticket.organisation_id,
                target_ticket_id=ticket.id,
            )
        else:
            catalog_rows = load_catalog_from_db(session, ticket.organisation_id)
        _, quote_issues = calculate_draft_quote(fields, field_issues, catalog_rows)
        media_issues: list[ValidationIssue] = []
        attachments = MediaAttachmentService(self._settings).list_attachments_for_ticket(
            session, organisation_id=ticket.organisation_id, ticket_id=ticket.id
        )
        for att in attachments:
            if att.media_type == "audio" and att.transcription_status == "failed":
                media_issues.append(
                    ValidationIssue(
                        code="AUDIO_TRANSCRIPTION_FAILED",
                        severity="error",
                        field_name=None,
                        message=(
                            f"Audio recording '{att.filename}' failed transcription; review the "
                            "original audio manually and confirm fields."
                        ),
                    )
                )
            elif att.media_type == "audio" and att.uncertain_numbers:
                tokens = ", ".join(str(u.get("token", "")) for u in att.uncertain_numbers)
                media_issues.append(
                    ValidationIssue(
                        code="UNCERTAIN_VOICE_NUMBERS",
                        severity="warning",
                        field_name="requested_total_units",
                        message=(
                            "Voice transcript flagged uncertain numbers for confirmation: "
                            f"{tokens}."
                        ),
                    )
                )
            elif att.media_type == "fabric_sample" and not (
                att.gsm_confirmed and att.composition_confirmed
            ):
                media_issues.append(
                    ValidationIssue(
                        code="SAMPLE_CONFIRMATION_REQUIRED",
                        severity="error",
                        field_name="gsm",
                        message=(
                            f"Physical fabric sample '{att.sample_id or att.filename}' requires "
                            "human confirmation of composition and GSM before quoting."
                        ),
                    )
                )
            elif att.media_type == "image" and not (
                att.gsm_confirmed and att.composition_confirmed
            ):
                media_issues.append(
                    ValidationIssue(
                        code="PHOTO_GSM_UNVERIFIED",
                        severity="warning",
                        field_name="gsm",
                        message=(
                            f"Reference photo '{att.filename}' cannot verify fabric GSM or "
                            "composition automatically."
                        ),
                    )
                )
        all_issues = [*field_issues, *quote_issues, *media_issues]
        decision = finalize_decision(fields, missing_fields, all_issues)
        return all_issues, decision.clarification_question, decision.is_complete

    def _record_field_changes(
        self,
        session: Session,
        ticket: Ticket,
        old_fields: ExtractedEnquiryFields,
        new_fields: ExtractedEnquiryFields,
        *,
        author_type: str,
        author_id: str | None,
        source_message_id: uuid.UUID | None,
        evidence_by_field: dict[str, EvidenceSpan],
        reason: str | None,
        confirmation_status: str = "confirmed",
    ) -> list[str]:
        changed_fields: list[str] = []
        for field_name in _TRACKED_FIELDS:
            old_val = getattr(old_fields, field_name)
            new_val = getattr(new_fields, field_name)
            if old_val == new_val:
                continue
            changed_fields.append(field_name)
            span = evidence_by_field.get(field_name)
            session.add(
                FieldHistory(
                    organisation_id=ticket.organisation_id,
                    ticket_id=ticket.id,
                    field_name=field_name,
                    old_value=_serialize_history_value(old_val),
                    new_value=_serialize_history_value(new_val),
                    source_message_id=source_message_id,
                    evidence_span=span.quote if span else None,
                    author_type=author_type,
                    author_id=author_id,
                    confirmation_status=confirmation_status,
                    reason=reason,
                )
            )
        return changed_fields

    def _apply_extracted_update(
        self,
        session: Session,
        ticket: Ticket,
        message: Message,
        text: str,
        provider_override: Literal["mock", "groq"] | None,
        simulate_timeout: bool,
        reference_time: datetime,
        timezone_name: str,
        correlation_id: str | None = None,
    ) -> None:
        worker_runner = ScopedToolRunner(
            WorkerContext(
                organisation_id=ticket.organisation_id,
                job_id=message.job_id,
                ticket_id=ticket.id,
                correlation_id=correlation_id,
            )
        )
        adapter = build_llm_adapter(self._settings, provider_override=provider_override)
        prior_ctx: str | None = None
        if adapter.provider_name == "groq":
            try:
                bundle, _, _ = MemoryService(self._settings).compile_ticket_context(
                    session,
                    organisation_id=ticket.organisation_id,
                    ticket_id=ticket.id,
                    query_text=text,
                )
                prior_ctx = bundle.render_user_prompt()
            except Exception:
                prior_ctx = _format_prior_context(ticket)

        try:
            extraction = adapter.extract(
                message=text,
                prior_message=prior_ctx,
                simulate_timeout=simulate_timeout,
            )
        except ModelGatewayError as exc:
            message.processing_status = "timeout" if exc.usage_status == "timeout" else "error"
            ticket.stage = "clarifying"
            ticket.next_action = (
                f"Extraction failed ({exc.code}); enter ticket fields manually from raw message."
            )
            return

        old_fields = _ticket_to_fields(ticket)
        delta_fields = extraction.fields

        # Resolve any newly extracted deadline_raw deterministically
        if delta_fields.deadline_date is None and delta_fields.deadline_raw:
            resolved_date = resolve_deadline(
                delta_fields.deadline_raw,
                reference_time=reference_time,
                timezone_name=timezone_name,
            )
            delta_fields = delta_fields.model_copy(update={"deadline_date": resolved_date})

        merged_fields = _merge_delta_fields(old_fields, delta_fields)
        total_changed = (
            old_fields.requested_total_units is not None
            and merged_fields.requested_total_units is not None
            and old_fields.requested_total_units != merged_fields.requested_total_units
        )
        fresh_sizes_provided = delta_fields.quantities_by_size is not None

        superseded_sizes = False
        if (
            total_changed
            and not fresh_sizes_provided
            and merged_fields.quantities_by_size is not None
            and sum(merged_fields.quantities_by_size.values())
            != merged_fields.requested_total_units
        ):
            superseded_sizes = True
            merged_fields = merged_fields.model_copy(update={"quantities_by_size": None})

        evidence_by_field = {span.field_name: span for span in extraction.evidence}
        _apply_fields_to_ticket(ticket, merged_fields)

        changed_fields = self._record_field_changes(
            session,
            ticket,
            old_fields,
            merged_fields,
            author_type="buyer",
            author_id=str(ticket.customer_id) if ticket.customer_id else None,
            source_message_id=message.id,
            evidence_by_field=evidence_by_field,
            reason="Buyer message extraction"
            if not total_changed
            else (
                f"Buyer updated total quantity from {old_fields.requested_total_units} "
                f"to {merged_fields.requested_total_units}"
            ),
        )

        # Log ambiguous extraction warnings separately without overwriting confirmed fields
        ambiguous_warnings = [w for w in extraction.warnings if "ambiguous" in w.lower()]
        for warn_text in ambiguous_warnings:
            field_guess = "requested_total_units" if "quantity" in warn_text.lower() else "gsm"
            session.add(
                FieldHistory(
                    organisation_id=ticket.organisation_id,
                    ticket_id=ticket.id,
                    field_name=field_guess,
                    old_value=_serialize_history_value(getattr(old_fields, field_guess)),
                    new_value=warn_text,
                    source_message_id=message.id,
                    evidence_span=(
                        evidence_by_field[field_guess].quote
                        if field_guess in evidence_by_field
                        else None
                    ),
                    author_type="buyer",
                    author_id=str(ticket.customer_id) if ticket.customer_id else None,
                    confirmation_status="ambiguous",
                    reason=warn_text,
                )
            )

        if any(f in _QUOTE_INVALIDATING_FIELDS for f in changed_fields):
            invalidation_msg = (
                f"Order total updated from {old_fields.requested_total_units} to "
                f"{merged_fields.requested_total_units}; fresh size split and re-quote required."
                if superseded_sizes
                else f"Ticket field(s) updated by buyer: {', '.join(changed_fields)}."
            )
            self._invalidate_active_quotes(session, ticket, reason=invalidation_msg)

        all_issues, _, is_complete = self._evaluate_ticket_readiness(
            session,
            ticket,
            raw_text=text,
            warnings=extraction.warnings,
            worker_runner=worker_runner,
        )
        has_ambiguous = bool(ambiguous_warnings)

        if superseded_sizes:
            ticket.stage = "clarifying"
            ticket.next_action = (
                f"Total changed to {merged_fields.requested_total_units}; "
                "request a fresh size split before re-quoting."
            )
        elif has_ambiguous or not is_complete or any(i.severity == "error" for i in all_issues):
            ticket.stage = "clarifying"
            ticket.next_action = (
                "Clarification needed with buyer before drafting quote."
                if not has_ambiguous
                else "Ambiguous buyer correction flagged; confirm exact specification."
            )
        elif ticket.stage in {"new", "clarifying", "in_review", "approved"}:
            ticket.stage = "ready"
            ticket.next_action = "All fields complete; create and review quotation draft."

        record_audit_event(
            session,
            organisation_id=ticket.organisation_id,
            actor_user_id=None,
            actor_role="worker",
            actor_type="worker",
            event_type="model.extraction_applied",
            resource_type="ticket",
            resource_id=str(ticket.id),
            ticket_id=ticket.id,
            correlation_id=correlation_id,
            diff_summary={
                "job_id": message.job_id,
                "provider": adapter.provider_name,
                "changed_fields": changed_fields,
                "superseded_sizes": superseded_sizes,
                "ambiguous_count": len(ambiguous_warnings),
                "resulting_stage": ticket.stage,
            },
        )

    def ingest_message(
        self,
        session: Session,
        req: IngestMessageRequest,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> IngestMessageResponse:
        """Idempotently ingest an inbound message, match threads, and extract updates."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        tz_name = (req.buyer_timezone or self._settings.default_timezone).strip()
        get_zoneinfo(tz_name)
        ref_dt = req.reference_time or datetime.now(UTC)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=UTC)

        existing = session.scalar(
            select(Message).where(
                Message.organisation_id == org_id,
                Message.channel == req.channel,
                Message.provider_message_id == req.provider_message_id,
            )
        )
        if existing is not None:
            existing_ticket = session.get(Ticket, existing.ticket_id)
            assert existing_ticket is not None
            if (
                principal is not None
                and principal.role == "sales_rep"
                and existing_ticket.owner_id != principal.user_id
            ):
                raise ForbiddenError(
                    "Sales representatives can only access assigned tickets."
                )
            return IngestMessageResponse(
                ticket_id=existing.ticket_id,
                job_id=existing.job_id,
                deduplicated=True,
                stage=cast(TicketStage, existing_ticket.stage),
                revision=existing_ticket.revision,
                reopen_prompt_pending=existing_ticket.reopen_prompt_pending,
                suggested_match_ticket_id=existing_ticket.suggested_match_ticket_id,
            )

        customer = self._get_or_create_customer(
            session=session,
            organisation_id=org_id,
            channel=req.channel,
            external_id=req.external_id,
            sender_name=req.sender_name,
            sender_phone=req.sender_phone,
        )

        matched_ticket: Ticket | None = None
        if req.thread_reference:
            matched_ticket = session.scalar(
                select(Ticket)
                .where(
                    Ticket.organisation_id == org_id,
                    Ticket.thread_reference == req.thread_reference,
                )
                .order_by(desc(Ticket.created_at))
                .limit(1)
            )

        if (
            matched_ticket is not None
            and principal is not None
            and principal.role == "sales_rep"
            and matched_ticket.owner_id != principal.user_id
        ):
            raise ForbiddenError(
                "Sales representatives cannot append messages to another rep's ticket."
            )

        is_new_ticket = matched_ticket is None
        if matched_ticket is None:
            matched_ticket = Ticket(
                organisation_id=org_id,
                customer_id=customer.id,
                owner_id=self._resolve_default_owner_id(session, org_id, principal),
                stage="new",
                thread_reference=req.thread_reference,
                buyer_timezone=tz_name,
            )
            session.add(matched_ticket)
            session.flush()
        else:
            matched_ticket.buyer_timezone = tz_name

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        new_message = Message(
            organisation_id=org_id,
            ticket_id=matched_ticket.id,
            channel=req.channel,
            provider_message_id=req.provider_message_id,
            external_id=req.external_id,
            thread_reference=req.thread_reference,
            direction="inbound",
            raw_text=req.text,
            quoted_text=req.quoted_text,
            metadata_json=req.metadata,
            buyer_timezone=tz_name,
            job_id=job_id,
            processing_status="processed",
        )

        try:
            with session.begin_nested():
                session.add(new_message)
                session.flush()
        except IntegrityError:
            # Concurrent duplicate delivery hit the unique constraint; return winner cleanly.
            session.rollback()
            winner = session.scalar(
                select(Message).where(
                    Message.organisation_id == org_id,
                    Message.channel == req.channel,
                    Message.provider_message_id == req.provider_message_id,
                )
            )
            if winner is None:
                raise
            winner_ticket = session.get(Ticket, winner.ticket_id)
            assert winner_ticket is not None
            return IngestMessageResponse(
                ticket_id=winner.ticket_id,
                job_id=winner.job_id,
                deduplicated=True,
                stage=cast(TicketStage, winner_ticket.stage),
                revision=winner_ticket.revision,
                reopen_prompt_pending=winner_ticket.reopen_prompt_pending,
                suggested_match_ticket_id=winner_ticket.suggested_match_ticket_id,
            )

        linked_attachments: list[Attachment] = []
        for raw_fid in req.file_ids:
            try:
                att_uuid = uuid.UUID(raw_fid)
            except ValueError:
                continue
            att = session.scalar(
                select(Attachment).where(
                    Attachment.id == att_uuid,
                    Attachment.organisation_id == org_id,
                )
            )
            if att is not None:
                att.ticket_id = matched_ticket.id
                att.message_id = new_message.id
                linked_attachments.append(att)

        has_failed_audio = req.simulate_transcription_failure or any(
            att.media_type == "audio" and att.transcription_status == "failed"
            for att in linked_attachments
        )
        uncertain_audio_flags = [
            flag
            for att in linked_attachments
            if att.media_type == "audio" and att.uncertain_numbers
            for flag in att.uncertain_numbers
        ]
        transcript_parts = [
            att.transcript_text.strip()
            for att in linked_attachments
            if att.transcript_text and att.transcript_text.strip() not in req.text
        ]
        extraction_text = "\n".join([req.text, *transcript_parts]) if transcript_parts else req.text

        wf_run_id: str | None = None
        wf_intent: str | None = matched_ticket.intent

        # Module 07: buyer reply or explicit opt-out automatically cancels scheduled follow-ups
        if not is_new_ticket:
            opted_out = detect_reminder_opt_out(req.text)
            cancel_active_reminders_for_ticket(
                session,
                organisation_id=org_id,
                ticket_id=matched_ticket.id,
                reason=(
                    "Buyer opted out of follow-up reminders"
                    if opted_out
                    else "Buyer replied before reminder due time"
                ),
                buyer_opted_out=opted_out,
                actor_user_id=principal.user_id if principal is not None else None,
                actor_role=principal.role if principal is not None else "worker",
                correlation_id=correlation_id,
            )

        if matched_ticket.stage == "closed":
            matched_ticket.reopen_prompt_pending = True
            matched_ticket.next_action = (
                "New reply received on closed ticket: choose Reopen or Split into new enquiry."
            )
            matched_ticket.revision += 1
        elif has_failed_audio:
            new_message.processing_status = "manual_review_required"
            matched_ticket.stage = "clarifying"
            matched_ticket.next_action = (
                "Audio transcription failed; review attached recording manually and enter "
                "enquiry details."
            )
            if not is_new_ticket:
                matched_ticket.revision += 1
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=principal.user_id if principal is not None else None,
                actor_role=principal.role if principal is not None else "worker",
                actor_type="worker",
                event_type="attachment.transcription_failed",
                resource_type="ticket",
                resource_id=str(matched_ticket.id),
                ticket_id=matched_ticket.id,
                correlation_id=correlation_id,
                diff_summary={"attachment_count": len(linked_attachments)},
            )
        else:
            self._apply_extracted_update(
                session=session,
                ticket=matched_ticket,
                message=new_message,
                text=extraction_text,
                provider_override=req.provider,
                simulate_timeout=req.simulate_timeout,
                reference_time=ref_dt,
                timezone_name=tz_name,
                correlation_id=correlation_id,
            )
            for flag in uncertain_audio_flags:
                session.add(
                    FieldHistory(
                        organisation_id=org_id,
                        ticket_id=matched_ticket.id,
                        field_name="requested_total_units",
                        old_value=_serialize_history_value(matched_ticket.requested_total_units),
                        new_value=str(flag.get("token", "")),
                        source_message_id=new_message.id,
                        evidence_span=str(flag.get("context", ""))[:200],
                        author_type="worker",
                        author_id="faster-whisper",
                        confirmation_status="ambiguous",
                        reason=str(flag.get("reason", "Uncertain spoken number")),
                    )
                )
            _, _, wf_complete = self._evaluate_ticket_readiness(
                session, matched_ticket, raw_text=extraction_text
            )
            if uncertain_audio_flags:
                matched_ticket.stage = "clarifying"
                matched_ticket.next_action = (
                    "Voice transcript flagged uncertain numbers for staff confirmation."
                )
            elif any(
                att.media_type == "fabric_sample"
                and not (att.gsm_confirmed and att.composition_confirmed)
                for att in linked_attachments
            ):
                matched_ticket.stage = "clarifying"
                matched_ticket.next_action = (
                    "Physical fabric sample attached; confirm fabric composition and GSM."
                )
            memory_svc = MemoryService(self._settings)
            _, memory_snapshot, valid_evidence_ids = memory_svc.compile_ticket_context(
                session,
                organisation_id=org_id,
                ticket_id=matched_ticket.id,
                query_text=extraction_text,
            )
            missing_questions = (
                [i.message for i in memory_snapshot.summary.confirmed_facts.get("issues", [])]
                if isinstance(
                    (memory_snapshot.summary.confirmed_facts if memory_snapshot.summary else {}).get(
                        "issues"
                    ),
                    list,
                )
                else []
            )
            if not matched_ticket.quantities_by_size and not missing_questions:
                missing_questions = ["Provide size-wise quantity breakdown."]
            wf_run = run_enquiry_workflow(
                session,
                settings=self._settings,
                organisation_id=org_id,
                ticket_id=matched_ticket.id,
                message_id=new_message.id,
                raw_text=extraction_text,
                fields=_ticket_to_fields(matched_ticket),
                is_complete=wf_complete and not uncertain_audio_flags,
                principal=principal,
                correlation_id=correlation_id,
                ticket_revision=matched_ticket.revision,
                open_questions=missing_questions,
                evidence_ids=valid_evidence_ids,
            )
            wf_run_id = wf_run.id
            wf_intent = wf_run.intent
            matched_ticket.intent = wf_run.intent
            if (
                wf_run.intent in {"policy_question", "complaint"}
                and matched_ticket.stage != "ready"
            ):
                matched_ticket.stage = "clarifying"
                if wf_run.manual_task_reason:
                    matched_ticket.next_action = wf_run.manual_task_reason
            elif wf_run.status == "paused_manual_task" and wf_run.manual_task_reason:
                matched_ticket.next_action = wf_run.manual_task_reason
            if not is_new_ticket:
                matched_ticket.revision += 1

        if is_new_ticket:
            suggested_id, suggested_reason = self._find_cross_channel_suggestion(
                session=session,
                organisation_id=org_id,
                new_ticket_id=matched_ticket.id,
                customer=customer,
                product=matched_ticket.product,
            )
            matched_ticket.suggested_match_ticket_id = suggested_id
            matched_ticket.suggested_match_reason = suggested_reason

        session.commit()
        session.refresh(matched_ticket)

        return IngestMessageResponse(
            ticket_id=matched_ticket.id,
            job_id=job_id,
            deduplicated=False,
            stage=cast(TicketStage, matched_ticket.stage),
            revision=matched_ticket.revision,
            reopen_prompt_pending=matched_ticket.reopen_prompt_pending,
            suggested_match_ticket_id=matched_ticket.suggested_match_ticket_id,
            workflow_run_id=wf_run_id,
            intent=wf_intent,
        )

    def list_tickets(
        self,
        session: Session,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        stage: str | None = None,
        principal: AuthPrincipal | None = None,
    ) -> list[TicketListItem]:
        """List tickets scoped by tenant and caller role ordered by most recently updated."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        stmt = (
            select(Ticket)
            .where(Ticket.organisation_id == org_id)
            .options(selectinload(Ticket.messages), selectinload(Ticket.quotes))
            .order_by(desc(Ticket.updated_at))
        )
        if principal is not None and principal.role == "sales_rep":
            stmt = stmt.where(Ticket.owner_id == principal.user_id)
        if stage:
            stmt = stmt.where(Ticket.stage == stage)

        tickets = session.scalars(stmt).all()
        users_by_id: dict[uuid.UUID, User] = {
            u.id: u
            for u in session.scalars(select(User).where(User.organisation_id == org_id))
        }
        customers_by_id: dict[uuid.UUID, Customer] = {
            c.id: c
            for c in session.scalars(select(Customer).where(Customer.organisation_id == org_id))
        }

        items: list[TicketListItem] = []
        for ticket in tickets:
            owner = users_by_id.get(ticket.owner_id) if ticket.owner_id else None
            customer = customers_by_id.get(ticket.customer_id) if ticket.customer_id else None
            active_quote = next((q for q in reversed(ticket.quotes) if q.is_valid), None)
            first_msg = ticket.messages[0] if ticket.messages else None
            items.append(
                TicketListItem(
                    id=ticket.id,
                    stage=cast(TicketStage, ticket.stage),
                    owner_name=owner.full_name if owner else None,
                    customer_name=(
                        customer.display_name or customer.external_id if customer else None
                    ),
                    channel=first_msg.channel if first_msg else None,
                    thread_reference=ticket.thread_reference,
                    next_action=ticket.next_action,
                    due_date=ticket.due_date,
                    revision=ticket.revision,
                    product=ticket.product,
                    requested_total_units=ticket.requested_total_units,
                    active_quote_subtotal=active_quote.goods_subtotal if active_quote else None,
                    active_quote_currency=active_quote.currency if active_quote else None,
                    reopen_prompt_pending=ticket.reopen_prompt_pending,
                    suggested_match_ticket_id=ticket.suggested_match_ticket_id,
                    updated_at=ticket.updated_at,
                )
            )
        return items

    def get_ticket_detail(
        self,
        session: Session,
        ticket_id: uuid.UUID,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
    ) -> TicketDetailResponse:
        """Fetch full ticket state strictly within verified tenant and role visibility."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        ticket = session.scalar(
            select(Ticket)
            .where(Ticket.id == ticket_id, Ticket.organisation_id == org_id)
            .options(
                selectinload(Ticket.messages),
                selectinload(Ticket.field_history),
                selectinload(Ticket.quotes).selectinload(Quote.lines),
            )
        )
        if ticket is None:
            raise NotFoundError(f"Ticket {ticket_id} not found.")

        if (
            principal is not None
            and principal.role == "sales_rep"
            and ticket.owner_id != principal.user_id
        ):
            raise ForbiddenError("Sales representatives can only view assigned tickets.")

        owner = session.get(User, ticket.owner_id) if ticket.owner_id else None
        customer = session.get(Customer, ticket.customer_id) if ticket.customer_id else None

        raw_combined = "\n".join(msg.raw_text for msg in ticket.messages)
        ambiguous_reasons = [
            fh.reason
            for fh in ticket.field_history
            if fh.confirmation_status == "ambiguous" and fh.reason
        ]
        issues, clarification, _ = self._evaluate_ticket_readiness(
            session, ticket, raw_text=raw_combined, warnings=ambiguous_reasons
        )

        can_approve = principal is None or principal.can_approve_quotes
        permitted_actions = ["edit_fields"]
        if ticket.stage in {"ready"}:
            permitted_actions.append("create_quote")
        if ticket.stage == "in_review" and can_approve:
            permitted_actions.extend(["approve_quote", "reject_quote"])
        if ticket.stage == "approved" and can_approve:
            permitted_actions.append("send_quote")
        if ticket.stage != "closed":
            permitted_actions.append("close_ticket")
        if ticket.stage == "closed":
            permitted_actions.append("reopen_ticket")
        if ticket.reopen_prompt_pending:
            permitted_actions.append("resolve_reopen_prompt")
        if ticket.suggested_match_ticket_id:
            permitted_actions.extend(["confirm_merge", "dismiss_merge"])
        if principal is not None and principal.role in {"approver", "admin"}:
            permitted_actions.append("assign_owner")

        outbox_rows = OutboxService(self._settings).list_outbox(
            session, organisation_id=org_id, ticket_id=ticket.id
        )
        outbox_by_quote: dict[uuid.UUID, OutboxMessage] = {}
        for ob in outbox_rows:
            if ob.quote_id is not None and ob.quote_id not in outbox_by_quote:
                outbox_by_quote[ob.quote_id] = ob

        quote_summaries = [_quote_to_summary(q, outbox_by_quote.get(q.id)) for q in ticket.quotes]
        active_quote = next((q for q in reversed(quote_summaries) if q.is_valid), None)
        attachments = MediaAttachmentService(self._settings).list_attachments_for_ticket(
            session, organisation_id=org_id, ticket_id=ticket.id
        )
        reminders = [
            reminder_to_record(r).model_dump(mode="json")
            for r in list_reminders_for_ticket(session, organisation_id=org_id, ticket_id=ticket.id)
        ]

        previous_enquiries: list[dict[str, Any]] = []
        if ticket.customer_id is not None:
            prev_stmt = (
                select(Ticket)
                .where(
                    Ticket.organisation_id == org_id,
                    Ticket.customer_id == ticket.customer_id,
                    Ticket.id != ticket.id,
                )
                .order_by(desc(Ticket.updated_at))
                .limit(10)
            )
            if principal is not None and principal.role == "sales_rep":
                prev_stmt = prev_stmt.where(Ticket.owner_id == principal.user_id)
            for pt in session.scalars(prev_stmt).all():
                previous_enquiries.append(
                    {
                        "id": str(pt.id),
                        "stage": pt.stage,
                        "product": pt.product,
                        "requested_total_units": pt.requested_total_units,
                        "due_date": pt.due_date.isoformat() if pt.due_date else None,
                        "merged_into_ticket_id": (
                            str(pt.merged_into_ticket_id) if pt.merged_into_ticket_id else None
                        ),
                        "updated_at": pt.updated_at.isoformat(),
                    }
                )

        merged_sources: list[dict[str, Any]] = []
        child_stmt = (
            select(Ticket)
            .where(
                Ticket.organisation_id == org_id,
                Ticket.merged_into_ticket_id == ticket.id,
            )
            .order_by(desc(Ticket.updated_at))
        )
        for child in session.scalars(child_stmt).all():
            snap = child.merged_snapshot_json or {}
            msg_ids = snap.get("message_ids", [])
            att_ids = snap.get("attachment_ids", [])
            merged_sources.append(
                {
                    "source_ticket_id": str(child.id),
                    "message_count": len(msg_ids) if isinstance(msg_ids, list) else 0,
                    "attachment_count": len(att_ids) if isinstance(att_ids, list) else 0,
                    "closed_reason": child.closed_reason,
                    "updated_at": child.updated_at.isoformat(),
                }
            )

        return TicketDetailResponse(
            id=ticket.id,
            organisation_id=ticket.organisation_id,
            stage=cast(TicketStage, ticket.stage),
            intent=ticket.intent,
            owner_id=ticket.owner_id,
            owner_name=owner.full_name if owner else None,
            customer_name=customer.display_name or customer.external_id if customer else None,
            customer_id=customer.id if customer else None,
            customer_email=(
                customer.email
                or (customer.external_id if "@" in customer.external_id else None)
                if customer is not None
                else None
            ),
            customer_phone=customer.phone if customer is not None else None,
            merged_into_ticket_id=ticket.merged_into_ticket_id,
            previous_enquiries=previous_enquiries,
            reminders=reminders,
            merged_sources=merged_sources,
            next_action=ticket.next_action,
            due_date=ticket.due_date,
            revision=ticket.revision,
            thread_reference=ticket.thread_reference,
            closed_outcome=ticket.closed_outcome,
            closed_reason=ticket.closed_reason,
            reopen_prompt_pending=ticket.reopen_prompt_pending,
            suggested_match_ticket_id=ticket.suggested_match_ticket_id,
            suggested_match_reason=ticket.suggested_match_reason,
            buyer_timezone=ticket.buyer_timezone,
            fields=_ticket_to_fields(ticket),
            issues=issues,
            clarification_question=clarification,
            permitted_actions=permitted_actions,
            messages=[
                MessageRecord(
                    id=m.id,
                    channel=m.channel,
                    provider_message_id=m.provider_message_id,
                    external_id=m.external_id,
                    thread_reference=m.thread_reference,
                    direction=m.direction,
                    raw_text=m.raw_text,
                    quoted_text=m.quoted_text,
                    metadata_json=m.metadata_json,
                    buyer_timezone=m.buyer_timezone,
                    job_id=m.job_id,
                    processing_status=m.processing_status,
                    created_at=m.created_at,
                )
                for m in ticket.messages
            ],
            field_history=[
                FieldHistoryRecord(
                    id=fh.id,
                    field_name=fh.field_name,
                    old_value=fh.old_value,
                    new_value=fh.new_value,
                    source_message_id=fh.source_message_id,
                    evidence_span=fh.evidence_span,
                    author_type=fh.author_type,
                    author_id=fh.author_id,
                    confirmation_status=fh.confirmation_status,
                    reason=fh.reason,
                    created_at=fh.created_at,
                )
                for fh in ticket.field_history
            ],
            active_quote=active_quote,
            quotes=quote_summaries,
            workflow_runs=list_workflow_runs_for_ticket(
                session,
                organisation_id=org_id,
                ticket_id=ticket.id,
            ),
            attachments=[_attachment_to_summary(att) for att in attachments],
            outbox_messages=[outbox_to_summary(ob) for ob in outbox_rows],
            created_at=ticket.created_at,
            updated_at=ticket.updated_at,
        )

    def patch_ticket(
        self,
        session: Session,
        ticket_id: uuid.UUID,
        req: TicketPatchRequest,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> TicketDetailResponse:
        """Apply optimistic-locked staff edits, lifecycle transitions, merges, or reopens."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        ticket = session.scalar(
            select(Ticket)
            .where(Ticket.id == ticket_id, Ticket.organisation_id == org_id)
            .options(selectinload(Ticket.messages))
        )
        if ticket is None:
            raise NotFoundError(f"Ticket {ticket_id} not found.")

        if (
            principal is not None
            and principal.role == "sales_rep"
            and ticket.owner_id != principal.user_id
        ):
            raise ForbiddenError("Sales representatives can only edit assigned tickets.")

        if ticket.revision != req.expected_revision:
            raise ConflictError(
                f"Ticket revision {req.expected_revision} is outdated; "
                f"current revision is {ticket.revision}.",
                details={
                    "expected_revision": req.expected_revision,
                    "current_revision": ticket.revision,
                },
            )

        actor_user_id = principal.user_id if principal is not None else None
        actor_role = principal.role if principal is not None else "staff"

        if req.owner_id is not None:
            if principal is not None and principal.role not in {"approver", "admin"}:
                raise ForbiddenError("Only approvers or administrators can reassign ticket owners.")
            target_membership = session.scalar(
                select(Membership).where(
                    Membership.user_id == req.owner_id,
                    Membership.organisation_id == org_id,
                    Membership.is_active.is_(True),
                )
            )
            if target_membership is None:
                raise DomainValidationError(
                    "Target owner must be an active member of this organisation."
                )
            old_owner = str(ticket.owner_id) if ticket.owner_id else None
            ticket.owner_id = req.owner_id
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                actor_type="human",
                event_type="access.ticket_reassigned",
                resource_type="ticket",
                resource_id=str(ticket.id),
                ticket_id=ticket.id,
                correlation_id=correlation_id,
                diff_summary={"old_owner_id": old_owner, "new_owner_id": str(req.owner_id)},
            )

        if req.merge_action == "dismiss":
            ticket.suggested_match_ticket_id = None
            ticket.suggested_match_reason = None
        elif req.merge_action == "confirm":
            if ticket.suggested_match_ticket_id is None:
                raise DomainValidationError("No suggested match exists on this ticket.")
            target = session.get(Ticket, ticket.suggested_match_ticket_id)
            if target is None or target.organisation_id != org_id:
                raise NotFoundError("Suggested target ticket not found.")
            moved_msg_ids: list[str] = []
            for msg in list(ticket.messages):
                moved_msg_ids.append(str(msg.id))
                msg.ticket_id = target.id
            moved_att_ids: list[str] = []
            for att in session.scalars(
                select(Attachment).where(
                    Attachment.organisation_id == org_id,
                    Attachment.ticket_id == ticket.id,
                )
            ).all():
                moved_att_ids.append(str(att.id))
                att.ticket_id = target.id
            moved_wf_ids: list[str] = []
            for wf in session.scalars(
                select(WorkspaceFile).where(
                    WorkspaceFile.organisation_id == org_id,
                    WorkspaceFile.ticket_id == ticket.id,
                )
            ).all():
                moved_wf_ids.append(str(wf.id))
                wf.ticket_id = target.id

            # Fill missing target specs only without double-counting quantities
            source_fields = _ticket_to_fields(ticket)
            target_fields = _ticket_to_fields(target)
            merged_fields = _merge_delta_fields(source_fields, target_fields)
            _apply_fields_to_ticket(target, merged_fields)

            session.add(
                FieldHistory(
                    organisation_id=org_id,
                    ticket_id=target.id,
                    field_name="requested_total_units",
                    old_value=_serialize_history_value(target.requested_total_units),
                    new_value=_serialize_history_value(merged_fields.requested_total_units),
                    source_message_id=None,
                    evidence_span=None,
                    author_type=actor_role,
                    author_id=str(actor_user_id) if actor_user_id else None,
                    confirmation_status="confirmed",
                    reason=(
                        f"Cross-channel merge from ticket {str(ticket.id)[:8]}; "
                        "retained unique quantity without double-counting."
                    ),
                )
            )

            ticket.merged_into_ticket_id = target.id
            ticket.merged_snapshot_json = {
                "prev_stage": ticket.stage,
                "message_ids": moved_msg_ids,
                "attachment_ids": moved_att_ids,
                "workspace_file_ids": moved_wf_ids,
            }
            cancel_active_reminders_for_ticket(
                session,
                organisation_id=org_id,
                ticket_id=ticket.id,
                reason=f"Ticket merged into {str(target.id)[:8]}",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                correlation_id=correlation_id,
            )

            target.revision += 1
            ticket.stage = "closed"
            ticket.closed_outcome = "withdrawn"
            ticket.closed_reason = f"Merged into ticket {target.id}"
            ticket.suggested_match_ticket_id = None
            ticket.suggested_match_reason = None
            ticket.revision += 1
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                actor_type="human",
                event_type="ticket.merged",
                resource_type="ticket",
                resource_id=str(ticket.id),
                ticket_id=target.id,
                correlation_id=correlation_id,
                diff_summary={
                    "source_ticket_id": str(ticket.id),
                    "target_ticket_id": str(target.id),
                    "retained_total_units": merged_fields.requested_total_units,
                },
            )
            session.commit()
            return self.get_ticket_detail(
                session,
                target.id,
                organisation_id=org_id,
                principal=principal,
            )

        if req.reopen_action is not None:
            if req.reopen_action == "keep_closed":
                ticket.reopen_prompt_pending = False
                ticket.next_action = "Closed enquiry kept closed."
            elif req.reopen_action == "reopen":
                ticket.reopen_prompt_pending = False
                ticket.closed_outcome = None
                ticket.closed_reason = None
                latest_msg = ticket.messages[-1] if ticket.messages else None
                ticket.stage = "clarifying"
                if latest_msg is not None:
                    self._apply_extracted_update(
                        session=session,
                        ticket=ticket,
                        message=latest_msg,
                        text=latest_msg.raw_text,
                        provider_override=None,
                        simulate_timeout=False,
                        reference_time=latest_msg.created_at,
                        timezone_name=ticket.buyer_timezone,
                        correlation_id=correlation_id,
                    )
            elif req.reopen_action == "split_new":
                if not ticket.messages:
                    raise DomainValidationError("No message to split into a new enquiry.")
                latest_msg = ticket.messages[-1]
                ticket.reopen_prompt_pending = False
                ticket.next_action = "Closed enquiry split into new ticket."
                split_ticket = Ticket(
                    organisation_id=org_id,
                    customer_id=ticket.customer_id,
                    owner_id=ticket.owner_id,
                    stage="new",
                    buyer_timezone=ticket.buyer_timezone,
                )
                session.add(split_ticket)
                session.flush()
                latest_msg.ticket_id = split_ticket.id
                self._apply_extracted_update(
                    session=session,
                    ticket=split_ticket,
                    message=latest_msg,
                    text=latest_msg.raw_text,
                    provider_override=None,
                    simulate_timeout=False,
                    reference_time=latest_msg.created_at,
                    timezone_name=split_ticket.buyer_timezone,
                    correlation_id=correlation_id,
                )

        if req.fields is not None:
            old_fields = _ticket_to_fields(ticket)
            new_fields = req.fields
            if new_fields.deadline_date is None and new_fields.deadline_raw:
                resolved = resolve_deadline(
                    new_fields.deadline_raw,
                    reference_time=datetime.now(UTC),
                    timezone_name=ticket.buyer_timezone,
                )
                new_fields = new_fields.model_copy(update={"deadline_date": resolved})

            total_changed = (
                old_fields.requested_total_units is not None
                and new_fields.requested_total_units is not None
                and old_fields.requested_total_units != new_fields.requested_total_units
            )
            if (
                total_changed
                and new_fields.quantities_by_size == old_fields.quantities_by_size
                and new_fields.quantities_by_size is not None
                and sum(new_fields.quantities_by_size.values())
                != new_fields.requested_total_units
            ):
                new_fields = new_fields.model_copy(update={"quantities_by_size": None})

            _apply_fields_to_ticket(ticket, new_fields)
            changed = self._record_field_changes(
                session,
                ticket,
                old_fields,
                new_fields,
                author_type="staff",
                author_id=str(actor_user_id) if actor_user_id else str(DEFAULT_SALES_REP_ID),
                source_message_id=None,
                evidence_by_field={},
                reason=req.correction_reason or "Manual staff edit",
            )
            invalidated = False
            if any(f in _QUOTE_INVALIDATING_FIELDS for f in changed):
                invalidated = self._invalidate_active_quotes(
                    session,
                    ticket,
                    reason=f"Staff edited field(s): {', '.join(changed)}.",
                )

            if changed:
                record_audit_event(
                    session,
                    organisation_id=org_id,
                    actor_user_id=actor_user_id,
                    actor_role=actor_role,
                    actor_type="human",
                    event_type="ticket.field_edited",
                    resource_type="ticket",
                    resource_id=str(ticket.id),
                    ticket_id=ticket.id,
                    correlation_id=correlation_id,
                    diff_summary={
                        "changed_fields": changed,
                        "quotes_invalidated": invalidated,
                        "reason": req.correction_reason,
                    },
                )

            _, _, is_complete = self._evaluate_ticket_readiness(
                session, ticket, raw_text="\n".join(m.raw_text for m in ticket.messages)
            )
            if req.stage is None and ticket.stage != "closed":
                ticket.stage = "ready" if is_complete else "clarifying"
                ticket.next_action = (
                    "All fields complete; create and review quotation draft."
                    if is_complete
                    else "Clarification needed with buyer before drafting quote."
                )

        if req.stage is not None:
            allowed = _ALLOWED_TRANSITIONS.get(ticket.stage, set())
            if req.stage not in allowed:
                raise DomainValidationError(
                    f"Cannot transition ticket from '{ticket.stage}' to '{req.stage}'. "
                    f"Allowed next stages: {sorted(allowed)}."
                )
            prev_stage = ticket.stage
            if req.stage == "closed":
                if not req.closed_outcome or not (req.closed_reason and req.closed_reason.strip()):
                    raise DomainValidationError(
                        "Closing a ticket requires closed_outcome (won/lost/withdrawn) "
                        "and a non-empty closed_reason."
                    )
                ticket.stage = "closed"
                ticket.closed_outcome = req.closed_outcome
                ticket.closed_reason = req.closed_reason.strip()
                ticket.next_action = f"Closed ({req.closed_outcome}): {ticket.closed_reason}"
                cancel_active_reminders_for_ticket(
                    session,
                    organisation_id=org_id,
                    ticket_id=ticket.id,
                    reason="Ticket closed",
                    actor_user_id=actor_user_id,
                    actor_role=actor_role,
                    correlation_id=correlation_id,
                )
            else:
                if ticket.stage == "closed":
                    ticket.closed_outcome = None
                    ticket.closed_reason = None
                    ticket.reopen_prompt_pending = False
                ticket.stage = req.stage
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                actor_type="human",
                event_type="ticket.stage_changed",
                resource_type="ticket",
                resource_id=str(ticket.id),
                ticket_id=ticket.id,
                correlation_id=correlation_id,
                diff_summary={"from_stage": prev_stage, "to_stage": ticket.stage},
            )

        if req.next_action is not None:
            ticket.next_action = req.next_action

        ticket.revision += 1
        MemoryService(self._settings).compile_ticket_context(
            session,
            organisation_id=org_id,
            ticket_id=ticket.id,
        )
        session.commit()
        return self.get_ticket_detail(
            session,
            ticket_id,
            organisation_id=org_id,
            principal=principal,
        )

    def unmerge_ticket(
        self,
        session: Session,
        *,
        ticket_id: uuid.UUID,
        source_ticket_id: uuid.UUID | None,
        reason: str | None,
        principal: AuthPrincipal,
        correlation_id: str | None = None,
    ) -> TicketDetailResponse:
        """Undo a mistaken cross-channel merge by restoring original messages and attachments."""
        org_id = principal.organisation_id
        bind_postgres_tenant_context(session, org_id)

        target = session.get(Ticket, ticket_id)
        if target is None or target.organisation_id != org_id:
            raise NotFoundError(f"Ticket {ticket_id} not found.")
        if principal.role == "sales_rep" and target.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives can only unmerge assigned tickets.")

        child_stmt = select(Ticket).where(
            Ticket.organisation_id == org_id,
            Ticket.merged_into_ticket_id == target.id,
        )
        if source_ticket_id is not None:
            child_stmt = child_stmt.where(Ticket.id == source_ticket_id)
        else:
            child_stmt = child_stmt.order_by(desc(Ticket.updated_at)).limit(1)

        source = session.scalar(child_stmt)
        if source is None:
            raise DomainValidationError("No merged child ticket is available to unmerge.")

        snap = source.merged_snapshot_json or {}
        msg_ids = [uuid.UUID(str(mid)) for mid in snap.get("message_ids", [])]
        att_ids = [uuid.UUID(str(aid)) for aid in snap.get("attachment_ids", [])]
        wf_ids = [uuid.UUID(str(wid)) for wid in snap.get("workspace_file_ids", [])]

        if msg_ids:
            for msg in session.scalars(
                select(Message).where(Message.id.in_(msg_ids), Message.organisation_id == org_id)
            ).all():
                msg.ticket_id = source.id
        if att_ids:
            for att in session.scalars(
                select(Attachment).where(
                    Attachment.id.in_(att_ids), Attachment.organisation_id == org_id
                )
            ).all():
                att.ticket_id = source.id
        if wf_ids:
            for wf in session.scalars(
                select(WorkspaceFile).where(
                    WorkspaceFile.id.in_(wf_ids), WorkspaceFile.organisation_id == org_id
                )
            ).all():
                wf.ticket_id = source.id

        session.flush()
        prev_stage = str(snap.get("prev_stage") or "clarifying")
        if prev_stage == "closed":
            prev_stage = "clarifying"
        source.merged_into_ticket_id = None
        source.merged_snapshot_json = None
        source.closed_outcome = None
        source.closed_reason = None
        source.stage = prev_stage
        source.next_action = (
            reason.strip()
            if reason and reason.strip()
            else f"Restored from unmerge of ticket {str(target.id)[:8]}."
        )
        source.revision += 1
        target.revision += 1

        record_audit_event(
            session,
            organisation_id=org_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            actor_type="human",
            event_type="ticket.unmerged",
            resource_type="ticket",
            resource_id=str(source.id),
            ticket_id=target.id,
            correlation_id=correlation_id,
            diff_summary={
                "source_ticket_id": str(source.id),
                "target_ticket_id": str(target.id),
                "restored_messages": len(msg_ids),
                "restored_attachments": len(att_ids),
                "reason": reason,
            },
        )
        session.commit()
        return self.get_ticket_detail(
            session,
            source.id,
            organisation_id=org_id,
            principal=principal,
        )
