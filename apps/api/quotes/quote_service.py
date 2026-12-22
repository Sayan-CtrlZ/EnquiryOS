"""Persistent quotation creation, PDF generation, revision-bound approval, & recheck."""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from db.models import (
    Approval,
    Attachment,
    Customer,
    Organisation,
    OutboxMessage,
    Quote,
    QuoteLine,
    Ticket,
)
from db.seed import DEFAULT_APPROVER_ID, DEFAULT_ORGANISATION_ID
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import (
    AuthPrincipal,
    bind_postgres_tenant_context,
    require_quote_approver,
)
from apps.api.config import Settings, get_settings
from apps.api.enquiries.decision import evaluate_enquiry_fields
from apps.api.enquiries.errors import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from apps.api.enquiries.ticket_schemas import (
    ApproveQuoteRequest,
    CreateQuoteRequest,
    PersistedQuoteLine,
    PersistedQuoteSummary,
    SendQuoteRequest,
)
from apps.api.enquiries.ticket_service import _ticket_to_fields
from apps.api.workflow.recovery import checkpoint_workflow_pause_or_action
from apps.api.integrations.outbox import OutboxService
from apps.api.knowledge.storage import PrivateObjectStore
from apps.api.quotes.pdf_generator import render_quote_pdf
from apps.api.quotes.schemas import QuoteExclusions
from apps.api.workflow.schemas import ApprovalRecordSummary
from apps.api.workflow.tools import (
    ToolValidationError,
    calculate_quote,
    resolve_sku_for_fields,
)

DEFAULT_QUOTE_TERMS = (
    "Goods-only pricing; freight, tax, and firm delivery date remain unconfirmed until scheduled."
)


def compute_quote_snapshot_hash(
    *,
    quote_revision: int,
    matched_sku: str | None,
    goods_subtotal: Decimal,
    discount_total: Decimal,
    currency: str,
    recipient: str,
    attachments_hash: str,
    terms_summary: str,
    lines: list[tuple[str, str, int, Decimal, str]],
) -> str:
    """Compute SHA-256 binding exact quote revision, total, lines, recipient & terms."""
    payload: dict[str, Any] = {
        "quote_revision": quote_revision,
        "matched_sku": matched_sku,
        "goods_subtotal": f"{goods_subtotal:.2f}",
        "discount_total": f"{discount_total:.2f}",
        "currency": currency,
        "recipient": recipient,
        "attachments_hash": attachments_hash,
        "terms_summary": terms_summary,
        "lines": [
            {
                "sku": sku,
                "size": size,
                "qty": qty,
                "unit_rate": f"{rate:.4f}",
                "rate_version": rv,
            }
            for sku, size, qty, rate, rv in sorted(lines)
        ],
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _to_summary(
    quote: Quote,
    *,
    approvals: list[Approval] | None = None,
    outbox: OutboxMessage | None = None,
) -> PersistedQuoteSummary:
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
        approvals=[
            ApprovalRecordSummary(
                id=ap.id,
                quote_id=ap.quote_id,
                quote_revision=ap.quote_revision,
                actor_user_id=ap.actor_user_id,
                actor_role=ap.actor_role,
                decision=ap.decision,
                reason=ap.reason,
                snapshot_hash=ap.snapshot_hash,
                recipient=ap.recipient,
                total_amount=ap.total_amount,
                currency=ap.currency,
                created_at=ap.created_at,
            )
            for ap in (approvals or [])
        ],
    )


class QuoteService:
    """Service managing validated quote drafts, versioned PDFs, approval binding & delivery."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._store = PrivateObjectStore(
            self._settings.local_storage_dir, self._settings.s3_bucket_name
        )

    def _customer_label(self, session: Session, ticket: Ticket) -> str:
        customer = session.get(Customer, ticket.customer_id) if ticket.customer_id else None
        if customer is None:
            return "Verified Buyer"
        return customer.email or customer.display_name or customer.external_id

    def _persist_quote_pdf(
        self,
        session: Session,
        *,
        organisation_id: uuid.UUID,
        ticket: Ticket,
        quote: Quote,
    ) -> str:
        org = session.get(Organisation, organisation_id)
        org_name = org.name if org else "EnquiryOS Workspace"
        pdf_bytes = render_quote_pdf(
            organisation_name=org_name,
            quote=quote,
            customer_label=self._customer_label(session, ticket),
        )
        key = self._store.save_quote_pdf_bytes(
            organisation_id=organisation_id,
            quote_id=quote.id,
            quote_revision=quote.quote_revision,
            pdf_bytes=pdf_bytes,
        )
        quote.pdf_object_key = key
        return key

    def _draft_new_revision_from_calc(
        self,
        session: Session,
        *,
        org_id: uuid.UUID,
        ticket: Ticket,
        matched_sku: str,
        size_quantities: dict[str, int],
        discount_code: str | None = None,
        invalidation_reason: str = "Superseded by newer quote revision.",
    ) -> Quote:
        calc = calculate_quote(
            session,
            organisation_id=org_id,
            sku=matched_sku,
            size_quantities=size_quantities,
            discount_code=discount_code,
        )
        if calc.has_stock_shortfall:
            short_desc = ", ".join(
                f"{ln.size}: need {ln.quantity}, avail {ln.available_units}"
                for ln in calc.lines
                if ln.shortfall_units > 0
            )
            raise DomainValidationError(
                f"Stock shortfall blocks draft quote ({short_desc}). "
                "Adjust quantities or propose an in-stock alternative."
            )

        prior_quotes = session.scalars(
            select(Quote).where(
                Quote.organisation_id == org_id,
                Quote.ticket_id == ticket.id,
                Quote.is_valid.is_(True),
            )
        ).all()
        for pq in prior_quotes:
            pq.is_valid = False
            pq.status = "invalidated"
            pq.invalidation_reason = invalidation_reason

        max_rev = session.scalar(
            select(func.coalesce(func.max(Quote.quote_revision), 0)).where(
                Quote.ticket_id == ticket.id
            )
        )
        next_quote_rev = (max_rev if max_rev is not None else 0) + 1

        new_quote = Quote(
            organisation_id=org_id,
            ticket_id=ticket.id,
            ticket_revision=ticket.revision + 1,
            quote_revision=next_quote_rev,
            status="in_review",
            matched_sku=calc.sku,
            goods_subtotal=calc.goods_subtotal,
            discount_total=calc.discount_total,
            currency=calc.currency,
            freight_status=calc.freight_status,
            tax_status=calc.tax_status,
            delivery_status=calc.delivery_status,
            stock_checked_at=calc.stock_checked_at,
            terms_summary=DEFAULT_QUOTE_TERMS,
            is_valid=True,
        )
        session.add(new_quote)
        session.flush()

        for line in calc.lines:
            session.add(
                QuoteLine(
                    organisation_id=org_id,
                    quote_id=new_quote.id,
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
            )
        session.flush()
        session.refresh(new_quote, attribute_names=["lines"])
        self._persist_quote_pdf(session, organisation_id=org_id, ticket=ticket, quote=new_quote)

        ticket.stage = "in_review"
        ticket.next_action = f"Quote revision v{next_quote_rev} awaiting operations approval."
        ticket.revision += 1
        new_quote.ticket_revision = ticket.revision
        return new_quote

    def _load_latest_outbox(
        self, session: Session, quote_id: uuid.UUID
    ) -> OutboxMessage | None:
        return session.scalar(
            select(OutboxMessage)
            .where(OutboxMessage.quote_id == quote_id)
            .order_by(desc(OutboxMessage.created_at))
            .limit(1)
        )

    def _load_approvals(self, session: Session, quote_id: uuid.UUID) -> list[Approval]:
        return list(
            session.scalars(
                select(Approval)
                .where(Approval.quote_id == quote_id)
                .order_by(desc(Approval.created_at))
            ).all()
        )

    def create_quote(
        self,
        session: Session,
        req: CreateQuoteRequest,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> PersistedQuoteSummary:
        """Validate ticket fields, execute server tools, generate PDF draft, and persist."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        ticket = session.scalar(
            select(Ticket)
            .where(Ticket.id == req.ticket_id, Ticket.organisation_id == org_id)
            .options(selectinload(Ticket.messages))
        )
        if ticket is None:
            raise NotFoundError(f"Ticket {req.ticket_id} not found.")

        if (
            principal is not None
            and principal.role == "sales_rep"
            and ticket.owner_id != principal.user_id
        ):
            raise ForbiddenError("Sales representatives can only draft quotes on assigned tickets.")

        if req.ticket_revision is not None and ticket.revision != req.ticket_revision:
            raise ConflictError(
                f"Ticket revision {req.ticket_revision} is stale; current revision is "
                f"{ticket.revision}.",
                details={
                    "expected_revision": req.ticket_revision,
                    "current_revision": ticket.revision,
                },
            )

        if ticket.stage == "closed":
            raise DomainValidationError("Cannot create a quote for a closed ticket.")

        unconfirmed_sample = session.scalar(
            select(Attachment)
            .where(
                Attachment.organisation_id == org_id,
                Attachment.ticket_id == ticket.id,
                Attachment.media_type == "fabric_sample",
                (Attachment.gsm_confirmed.is_(False))
                | (Attachment.composition_confirmed.is_(False)),
            )
            .limit(1)
        )
        if unconfirmed_sample is not None:
            raise DomainValidationError(
                f"Fabric sample '{unconfirmed_sample.sample_id or unconfirmed_sample.filename}' "
                "requires human confirmation of fabric composition and GSM before quoting."
            )

        fields = _ticket_to_fields(ticket)
        raw_text = "\n".join(m.raw_text for m in ticket.messages)
        missing_fields, field_issues = evaluate_enquiry_fields(fields, raw_message=raw_text)
        if (
            missing_fields
            or any(i.severity == "error" for i in field_issues)
            or not fields.quantities_by_size
        ):
            reasons = "; ".join(i.message for i in field_issues if i.severity == "error")
            raise DomainValidationError(
                f"Cannot create quote until ticket requirements are complete: {reasons}"
            )

        sku = resolve_sku_for_fields(
            session,
            organisation_id=org_id,
            product_name=fields.product,
            colour=fields.colour,
            material=fields.material,
            gsm=fields.gsm,
        )
        if sku is None:
            raise DomainValidationError("No unique approved catalog SKU matches ticket fields.")

        try:
            new_quote = self._draft_new_revision_from_calc(
                session,
                org_id=org_id,
                ticket=ticket,
                matched_sku=sku,
                size_quantities=fields.quantities_by_size,
                discount_code=req.discount_code,
            )
        except ToolValidationError as exc:
            raise DomainValidationError(f"{exc.code}: {exc.message}") from exc

        record_audit_event(
            session,
            organisation_id=org_id,
            actor_user_id=principal.user_id if principal is not None else None,
            actor_role=principal.role if principal is not None else "staff",
            actor_type="human",
            event_type="quote.created",
            resource_type="quote",
            resource_id=str(new_quote.id),
            ticket_id=ticket.id,
            correlation_id=correlation_id,
            diff_summary={
                "quote_revision": new_quote.quote_revision,
                "ticket_revision": ticket.revision,
                "matched_sku": new_quote.matched_sku,
                "goods_subtotal": str(new_quote.goods_subtotal),
                "discount_total": str(new_quote.discount_total),
                "currency": new_quote.currency,
                "pdf_ready": bool(new_quote.pdf_object_key),
            },
        )
        checkpoint_workflow_pause_or_action(
            session,
            settings=self._settings,
            organisation_id=org_id,
            ticket_id=ticket.id,
            ticket_revision=ticket.revision,
            node_name="awaiting_approval",
            checkpoint_phase="before_pause",
            status="paused_approval",
            pending_approval=True,
            quote=new_quote,
            idempotency_key=f"approval:{ticket.id}:q{new_quote.quote_revision}:t{ticket.revision}",
        )

        session.commit()
        loaded = session.scalar(
            select(Quote).where(Quote.id == new_quote.id).options(selectinload(Quote.lines))
        )
        assert loaded is not None
        return _to_summary(loaded, approvals=self._load_approvals(session, loaded.id))

    def get_quote_pdf(
        self,
        session: Session,
        *,
        quote_id: uuid.UUID,
        principal: AuthPrincipal,
    ) -> tuple[bytes, int]:
        """Return versioned PDF bytes for an authorised caller inside the same workspace."""
        bind_postgres_tenant_context(session, principal.organisation_id)
        quote = session.scalar(
            select(Quote)
            .where(Quote.id == quote_id, Quote.organisation_id == principal.organisation_id)
            .options(selectinload(Quote.lines))
        )
        if quote is None:
            raise NotFoundError(f"Quote {quote_id} not found.")

        ticket = session.get(Ticket, quote.ticket_id)
        if ticket is None or ticket.organisation_id != principal.organisation_id:
            raise NotFoundError("Parent ticket not found.")
        if principal.role == "sales_rep" and ticket.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives cannot access PDFs for unassigned tickets.")

        pdf_bytes = (
            self._store.read_tenant_object(
                organisation_id=principal.organisation_id,
                storage_key=quote.pdf_object_key,
            )
            if quote.pdf_object_key
            else None
        )
        if pdf_bytes is None:
            self._persist_quote_pdf(
                session,
                organisation_id=principal.organisation_id,
                ticket=ticket,
                quote=quote,
            )
            session.commit()
            assert quote.pdf_object_key is not None
            pdf_bytes = self._store.read_tenant_object(
                organisation_id=principal.organisation_id,
                storage_key=quote.pdf_object_key,
            )
        assert pdf_bytes is not None
        return pdf_bytes, quote.quote_revision

    def approve_quote(
        self,
        session: Session,
        quote_id: uuid.UUID,
        req: ApproveQuoteRequest,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> PersistedQuoteSummary:
        """Approve or reject a specific quote revision with full snapshot binding."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        if principal is not None:
            require_quote_approver(principal)

        quote = session.scalar(
            select(Quote)
            .where(Quote.id == quote_id, Quote.organisation_id == org_id)
            .options(selectinload(Quote.lines))
        )
        if quote is None:
            raise NotFoundError(f"Quote {quote_id} not found.")

        ticket = session.get(Ticket, quote.ticket_id)
        if ticket is None or ticket.organisation_id != org_id:
            raise NotFoundError("Parent ticket not found.")

        if not quote.is_valid or quote.status == "invalidated":
            raise ConflictError(
                f"Quote revision {quote.quote_revision} was invalidated "
                f"({quote.invalidation_reason or 'ticket changed'}). Create a new quote.",
                details={"quote_revision": quote.quote_revision, "status": quote.status},
            )

        # Double-click idempotency for repeat Approve requests on an already-approved quote
        if (
            req.decision == "approve"
            and quote.status in {"approved", "sent"}
            and quote.quote_revision == req.quote_revision
        ):
            return _to_summary(quote, approvals=self._load_approvals(session, quote.id))

        if quote.quote_revision != req.quote_revision or ticket.revision != quote.ticket_revision:
            raise ConflictError(
                "Quote or ticket revision is stale; refresh and re-verify before deciding.",
                details={
                    "expected_quote_revision": req.quote_revision,
                    "current_quote_revision": quote.quote_revision,
                },
            )

        approver_id_str = (
            str(principal.user_id) if principal is not None else str(DEFAULT_APPROVER_ID)
        )
        actor_role = principal.role if principal is not None else "approver"
        recipient = (req.recipient or self._customer_label(session, ticket)).strip()
        attachments_hash = req.attachments_hash or "no-attachments"
        terms = (req.terms_summary or quote.terms_summary or DEFAULT_QUOTE_TERMS).strip()
        snapshot_hash = compute_quote_snapshot_hash(
            quote_revision=quote.quote_revision,
            matched_sku=quote.matched_sku,
            goods_subtotal=quote.goods_subtotal,
            discount_total=quote.discount_total,
            currency=quote.currency,
            recipient=recipient,
            attachments_hash=attachments_hash,
            terms_summary=terms,
            lines=[
                (ln.sku, ln.size, ln.quantity, ln.unit_rate, ln.rate_version)
                for ln in quote.lines
            ],
        )

        if req.decision == "approve":
            if quote.status != "in_review":
                raise DomainValidationError(
                    f"Cannot approve quote in status '{quote.status}'."
                )

            # Live rate/stock verification before approving
            if quote.matched_sku and quote.lines:
                size_map = {ln.size: ln.quantity for ln in quote.lines}
                try:
                    live_calc = calculate_quote(
                        session,
                        organisation_id=org_id,
                        sku=quote.matched_sku,
                        size_quantities=size_map,
                    )
                except ToolValidationError as exc:
                    raise DomainValidationError(f"Rate/stock check failed: {exc.message}") from exc

                if live_calc.goods_subtotal != quote.goods_subtotal:
                    mismatch_reason = (
                        f"Rate changed before approval ({quote.currency} "
                        f"{quote.goods_subtotal:.2f} -> {live_calc.goods_subtotal:.2f})."
                    )
                    quote.is_valid = False
                    quote.status = "invalidated"
                    quote.invalidation_reason = mismatch_reason
                    session.add(
                        Approval(
                            organisation_id=org_id,
                            quote_id=quote.id,
                            ticket_id=ticket.id,
                            quote_revision=quote.quote_revision,
                            actor_user_id=principal.user_id if principal is not None else None,
                            actor_role=actor_role,
                            decision="blocked",
                            reason=mismatch_reason,
                            snapshot_hash=snapshot_hash,
                            recipient=recipient,
                            attachments_hash=attachments_hash,
                            terms_summary=terms,
                            total_amount=quote.goods_subtotal,
                            currency=quote.currency,
                            correlation_id=correlation_id,
                        )
                    )
                    revised = self._draft_new_revision_from_calc(
                        session,
                        org_id=org_id,
                        ticket=ticket,
                        matched_sku=quote.matched_sku,
                        size_quantities=size_map,
                        invalidation_reason=mismatch_reason,
                    )
                    session.commit()
                    raise ConflictError(
                        mismatch_reason,
                        details={
                            "revised_quote_id": str(revised.id),
                            "revised_quote_revision": revised.quote_revision,
                            "revised_goods_subtotal": f"{revised.goods_subtotal:.2f}",
                        },
                    )

            quote.status = "approved"
            quote.approved_by = approver_id_str
            quote.approved_at = datetime.now(UTC)
            quote.approval_snapshot_hash = snapshot_hash
            quote.approved_recipient = recipient
            quote.terms_summary = terms
            self._persist_quote_pdf(session, organisation_id=org_id, ticket=ticket, quote=quote)

            ticket.stage = "approved"
            ticket.next_action = (
                f"Quote v{quote.quote_revision} approved; ready for delivery verification."
            )
            ticket.revision += 1
            quote.ticket_revision = ticket.revision

            session.add(
                Approval(
                    organisation_id=org_id,
                    quote_id=quote.id,
                    ticket_id=ticket.id,
                    quote_revision=quote.quote_revision,
                    actor_user_id=principal.user_id if principal is not None else None,
                    actor_role=actor_role,
                    decision="approved",
                    reason=req.reason or "Operations approval bound to revision snapshot.",
                    snapshot_hash=snapshot_hash,
                    recipient=recipient,
                    attachments_hash=attachments_hash,
                    terms_summary=terms,
                    total_amount=quote.goods_subtotal,
                    currency=quote.currency,
                    correlation_id=correlation_id,
                )
            )
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=principal.user_id if principal is not None else None,
                actor_role=actor_role,
                actor_type="human",
                event_type="quote.approved",
                resource_type="quote",
                resource_id=str(quote.id),
                ticket_id=ticket.id,
                correlation_id=correlation_id,
                diff_summary={
                    "decision": "approve",
                    "quote_revision": quote.quote_revision,
                    "ticket_revision": ticket.revision,
                    "matched_sku": quote.matched_sku,
                    "goods_subtotal": str(quote.goods_subtotal),
                    "currency": quote.currency,
                    "snapshot_hash": snapshot_hash,
                },
            )
            checkpoint_workflow_pause_or_action(
                session,
                settings=self._settings,
                organisation_id=org_id,
                ticket_id=ticket.id,
                ticket_revision=ticket.revision,
                node_name="before_outbox_send",
                checkpoint_phase="before_external_action",
                status="paused_before_send",
                pending_approval=False,
                quote=quote,
                idempotency_key=f"quote-send:{quote.id}:v{quote.quote_revision}",
            )
        else:
            if not (req.reason and req.reason.strip()):
                raise DomainValidationError("Rejecting a quote requires a non-empty reason.")
            quote.status = "rejected"
            quote.is_valid = False
            quote.rejection_reason = req.reason.strip()
            ticket.stage = "clarifying"
            ticket.next_action = f"Quote v{quote.quote_revision} rejected: {quote.rejection_reason}"
            ticket.revision += 1
            session.add(
                Approval(
                    organisation_id=org_id,
                    quote_id=quote.id,
                    ticket_id=ticket.id,
                    quote_revision=quote.quote_revision,
                    actor_user_id=principal.user_id if principal is not None else None,
                    actor_role=actor_role,
                    decision="rejected",
                    reason=quote.rejection_reason,
                    snapshot_hash=snapshot_hash,
                    recipient=recipient,
                    attachments_hash=attachments_hash,
                    terms_summary=terms,
                    total_amount=quote.goods_subtotal,
                    currency=quote.currency,
                    correlation_id=correlation_id,
                )
            )
            record_audit_event(
                session,
                organisation_id=org_id,
                actor_user_id=principal.user_id if principal is not None else None,
                actor_role=actor_role,
                actor_type="human",
                event_type="quote.rejected",
                resource_type="quote",
                resource_id=str(quote.id),
                ticket_id=ticket.id,
                correlation_id=correlation_id,
                diff_summary={
                    "decision": "reject",
                    "quote_revision": quote.quote_revision,
                    "ticket_revision": ticket.revision,
                    "reason": quote.rejection_reason,
                },
            )

        session.commit()
        session.refresh(quote)
        return _to_summary(quote, approvals=self._load_approvals(session, quote.id))

    def send_quote(
        self,
        session: Session,
        quote_id: uuid.UUID,
        req: SendQuoteRequest,
        organisation_id: uuid.UUID = DEFAULT_ORGANISATION_ID,
        principal: AuthPrincipal | None = None,
        correlation_id: str | None = None,
    ) -> PersistedQuoteSummary:
        """Recheck approval binding, live rates/stock, and dispatch once idempotently."""
        org_id = principal.organisation_id if principal is not None else organisation_id
        bind_postgres_tenant_context(session, org_id)

        if principal is not None:
            require_quote_approver(principal)

        quote = session.scalar(
            select(Quote)
            .where(Quote.id == quote_id, Quote.organisation_id == org_id)
            .options(selectinload(Quote.lines))
        )
        if quote is None:
            raise NotFoundError(f"Quote {quote_id} not found.")

        ticket = session.get(Ticket, quote.ticket_id)
        if ticket is None or ticket.organisation_id != org_id:
            raise NotFoundError("Parent ticket not found.")

        if not quote.is_valid or quote.status == "invalidated":
            raise ConflictError(
                "Cannot send an invalidated quote; create and approve a fresh revision."
            )

        # Double-click idempotency: second Send returns the same simulation ID without extra sends
        if quote.status == "sent" and quote.quote_revision == req.quote_revision:
            return _to_summary(
                quote,
                approvals=self._load_approvals(session, quote.id),
                outbox=self._load_latest_outbox(session, quote.id),
            )

        existing_outbox = self._load_latest_outbox(session, quote.id)
        if existing_outbox is not None and existing_outbox.status == "unknown_reconcile":
            raise ConflictError(
                "Delivery status is uncertain after timeout; reconcile outbox record "
                "before retrying send.",
                details={"outbox_id": str(existing_outbox.id), "status": existing_outbox.status},
            )

        if quote.status != "approved":
            raise DomainValidationError(
                f"Quote must be approved before sending (current status: '{quote.status}')."
            )

        if quote.quote_revision != req.quote_revision or ticket.revision != quote.ticket_revision:
            raise ConflictError("Quote revision mismatch; reload before sending.")

        actor_role = principal.role if principal is not None else "approver"
        bound_recipient = quote.approved_recipient or self._customer_label(session, ticket)
        if req.recipient and req.recipient.strip() != bound_recipient:
            reason = (
                f"Recipient changed after approval ('{bound_recipient}' -> "
                f"'{req.recipient.strip()}'); fresh approval required."
            )
            quote.is_valid = False
            quote.status = "invalidated"
            quote.invalidation_reason = reason
            session.add(
                Approval(
                    organisation_id=org_id,
                    quote_id=quote.id,
                    ticket_id=ticket.id,
                    quote_revision=quote.quote_revision,
                    actor_user_id=principal.user_id if principal is not None else None,
                    actor_role=actor_role,
                    decision="blocked",
                    reason=reason,
                    snapshot_hash=quote.approval_snapshot_hash or "",
                    recipient=req.recipient.strip(),
                    total_amount=quote.goods_subtotal,
                    currency=quote.currency,
                    correlation_id=correlation_id,
                )
            )
            session.commit()
            raise ConflictError(reason)

        # Re-check live rates and stock immediately before delivery
        if quote.matched_sku and quote.lines:
            size_map = {ln.size: ln.quantity for ln in quote.lines}
            try:
                live_calc = calculate_quote(
                    session,
                    organisation_id=org_id,
                    sku=quote.matched_sku,
                    size_quantities=size_map,
                )
            except ToolValidationError as exc:
                reason = f"Pre-delivery check failed ({exc.code}): {exc.message}"
                quote.is_valid = False
                quote.status = "invalidated"
                quote.invalidation_reason = reason
                ticket.stage = "clarifying"
                ticket.next_action = reason
                ticket.revision += 1
                session.add(
                    Approval(
                        organisation_id=org_id,
                        quote_id=quote.id,
                        ticket_id=ticket.id,
                        quote_revision=quote.quote_revision,
                        actor_user_id=principal.user_id if principal is not None else None,
                        actor_role=actor_role,
                        decision="blocked",
                        reason=reason,
                        snapshot_hash=quote.approval_snapshot_hash or "",
                        recipient=bound_recipient,
                        total_amount=quote.goods_subtotal,
                        currency=quote.currency,
                        correlation_id=correlation_id,
                    )
                )
                session.commit()
                raise ConflictError(reason) from exc

            rate_changed = (
                live_calc.goods_subtotal != quote.goods_subtotal
                or live_calc.currency != quote.currency
            )
            if rate_changed:
                reason = (
                    f"Rate changed before delivery (approved {quote.currency} "
                    f"{quote.goods_subtotal:.2f}, current {live_calc.currency} "
                    f"{live_calc.goods_subtotal:.2f}); fresh approval required."
                )
                quote.is_valid = False
                quote.status = "invalidated"
                quote.invalidation_reason = reason
                session.add(
                    Approval(
                        organisation_id=org_id,
                        quote_id=quote.id,
                        ticket_id=ticket.id,
                        quote_revision=quote.quote_revision,
                        actor_user_id=principal.user_id if principal is not None else None,
                        actor_role=actor_role,
                        decision="blocked",
                        reason=reason,
                        snapshot_hash=quote.approval_snapshot_hash or "",
                        recipient=bound_recipient,
                        total_amount=quote.goods_subtotal,
                        currency=quote.currency,
                        correlation_id=correlation_id,
                    )
                )
                record_audit_event(
                    session,
                    organisation_id=org_id,
                    actor_user_id=principal.user_id if principal is not None else None,
                    actor_role=actor_role,
                    actor_type="human",
                    event_type="quote.send_blocked",
                    resource_type="quote",
                    resource_id=str(quote.id),
                    ticket_id=ticket.id,
                    correlation_id=correlation_id,
                    diff_summary={
                        "reason": reason,
                        "approved_subtotal": str(quote.goods_subtotal),
                        "current_subtotal": str(live_calc.goods_subtotal),
                    },
                )
                revised = self._draft_new_revision_from_calc(
                    session,
                    org_id=org_id,
                    ticket=ticket,
                    matched_sku=quote.matched_sku,
                    size_quantities=size_map,
                    invalidation_reason=reason,
                )
                session.commit()
                raise ConflictError(
                    reason,
                    details={
                        "invalidated_quote_id": str(quote.id),
                        "revised_quote_id": str(revised.id),
                        "revised_quote_revision": revised.quote_revision,
                        "revised_goods_subtotal": f"{revised.goods_subtotal:.2f}",
                    },
                )

            if live_calc.has_stock_shortfall:
                reason = "Pre-delivery stock check detected shortfall; fresh review required."
                quote.is_valid = False
                quote.status = "invalidated"
                quote.invalidation_reason = reason
                ticket.stage = "clarifying"
                ticket.next_action = reason
                ticket.revision += 1
                session.add(
                    Approval(
                        organisation_id=org_id,
                        quote_id=quote.id,
                        ticket_id=ticket.id,
                        quote_revision=quote.quote_revision,
                        actor_user_id=principal.user_id if principal is not None else None,
                        actor_role=actor_role,
                        decision="blocked",
                        reason=reason,
                        snapshot_hash=quote.approval_snapshot_hash or "",
                        recipient=bound_recipient,
                        total_amount=quote.goods_subtotal,
                        currency=quote.currency,
                        correlation_id=correlation_id,
                    )
                )
                session.commit()
                raise ConflictError(reason)

        idempotency_key = (
            req.idempotency_key.strip()
            if req.idempotency_key and req.idempotency_key.strip()
            else f"quote-{quote.id}-rev-{quote.quote_revision}-{req.channel.strip()}"
        )
        ticket_attachments: list[dict[str, Any]] = [
            {"attachment_id": str(a.id), "filename": a.filename, "media_type": a.media_type}
            for a in session.scalars(
                select(Attachment).where(
                    Attachment.organisation_id == org_id,
                    Attachment.ticket_id == ticket.id,
                )
            ).all()
        ]
        if quote.pdf_object_key:
            ticket_attachments.append(
                {
                    "type": "quote_pdf",
                    "quote_revision": quote.quote_revision,
                    "storage_key": quote.pdf_object_key,
                }
            )

        outbox_row, was_dedup = OutboxService(self._settings).enqueue_in_tx(
            session,
            organisation_id=org_id,
            ticket_id=ticket.id,
            quote_id=quote.id,
            idempotency_key=idempotency_key,
            channel=req.channel,
            recipient=bound_recipient,
            subject=f"Quotation Draft v{quote.quote_revision} ({quote.matched_sku or 'EnquiryOS'})",
            body_text=(
                f"Approved Quotation v{quote.quote_revision}: "
                f"{quote.currency} {quote.goods_subtotal:.2f}. "
                f"Terms: {quote.terms_summary or DEFAULT_QUOTE_TERMS}"
            ),
            attachments=ticket_attachments or None,
            actor_user_id=principal.user_id if principal is not None else None,
            actor_role=actor_role,
            correlation_id=correlation_id,
            simulate_timeout=req.simulate_timeout,
        )

        quote.delivery_channel = req.channel
        if outbox_row.status == "unknown_reconcile":
            if was_dedup:
                raise ConflictError(
                    "Delivery status is uncertain after timeout; reconcile outbox record "
                    "before retrying send.",
                    details={"outbox_id": str(outbox_row.id), "status": outbox_row.status},
                )
            ticket.next_action = (
                f"Delivery timeout for Quote v{quote.quote_revision} ({str(outbox_row.id)[:8]}); "
                "reconcile outbox status before retrying."
            )
            session.commit()
            session.refresh(quote)
            return _to_summary(
                quote,
                approvals=self._load_approvals(session, quote.id),
                outbox=outbox_row,
            )

        if outbox_row.status == "manual_queue":
            ticket.next_action = (
                f"Channel '{req.channel}' unavailable; Quote v{quote.quote_revision} held in "
                f"manual send queue ({str(outbox_row.id)[:8]})."
            )
            session.commit()
            session.refresh(quote)
            return _to_summary(
                quote,
                approvals=self._load_approvals(session, quote.id),
                outbox=outbox_row,
            )

        quote.status = "sent"
        quote.sent_at = outbox_row.sent_at or datetime.now(UTC)
        quote.delivery_simulation_id = (
            outbox_row.provider_message_id or f"sim_{uuid.uuid4().hex[:12]}"
        )
        ticket.stage = "sent"
        ticket.next_action = (
            f"Quote v{quote.quote_revision} dispatched via labelled simulator "
            f"({quote.delivery_simulation_id})."
            if req.channel.startswith("simulated_") or req.channel == "simulator"
            else f"Quote v{quote.quote_revision} dispatched via {req.channel} "
            f"({quote.delivery_simulation_id})."
        )
        ticket.revision += 1
        quote.ticket_revision = ticket.revision

        session.add(
            Approval(
                organisation_id=org_id,
                quote_id=quote.id,
                ticket_id=ticket.id,
                quote_revision=quote.quote_revision,
                actor_user_id=principal.user_id if principal is not None else None,
                actor_role=actor_role,
                decision="sent",
                reason=f"Verified delivery via {req.channel}",
                snapshot_hash=quote.approval_snapshot_hash or "",
                recipient=bound_recipient,
                total_amount=quote.goods_subtotal,
                currency=quote.currency,
                correlation_id=correlation_id,
            )
        )
        record_audit_event(
            session,
            organisation_id=org_id,
            actor_user_id=principal.user_id if principal is not None else None,
            actor_role=actor_role,
            actor_type="human",
            event_type="quote.sent",
            resource_type="quote",
            resource_id=str(quote.id),
            ticket_id=ticket.id,
            correlation_id=correlation_id,
            diff_summary={
                "quote_revision": quote.quote_revision,
                "channel": req.channel,
                "delivery_simulation_id": quote.delivery_simulation_id,
                "outbox_id": str(outbox_row.id),
                "snapshot_hash": quote.approval_snapshot_hash,
            },
        )
        checkpoint_workflow_pause_or_action(
            session,
            settings=self._settings,
            organisation_id=org_id,
            ticket_id=ticket.id,
            ticket_revision=ticket.revision,
            node_name="dispatched",
            checkpoint_phase="external_action_queued",
            status="completed",
            pending_approval=False,
            quote=quote,
            outbox=outbox_row,
            idempotency_key=outbox_row.idempotency_key,
        )

        session.commit()
        session.refresh(quote)
        return _to_summary(
            quote,
            approvals=self._load_approvals(session, quote.id),
            outbox=outbox_row,
        )
