"""Server-validated deterministic commercial tools (check_stock, get_rate, calculate_quote)."""

import json
import time
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from db.models import InventorySnapshot, Product, RateVersion, ToolCall, Variant
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import redact_value
from apps.api.auth.context import bind_postgres_tenant_context
from apps.api.workflow.schemas import (
    CalculatedLine,
    QuoteCalculationResult,
    RateLookupResult,
    RateTierQuote,
    StockAlternativeSuggestion,
    StockLookupResult,
    StockVariantAvailability,
)

# Explicit server-authorized discount rules (models cannot invent arbitrary discounts)
_AUTHORIZED_DISCOUNTS: dict[str, tuple[int, Decimal]] = {
    "VOLUME5": (500, Decimal("0.05")),
    "EXPORT10": (1000, Decimal("0.10")),
}


class ToolValidationError(Exception):
    """Structured domain failure from a server-validated commercial tool."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def resolve_sku_for_fields(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    product_name: str | None,
    colour: str | None,
    material: str | None,
    gsm: int | None,
) -> str | None:
    """Resolve matching catalog SKU inside caller's organisation cleanly."""
    products = session.scalars(
        select(Product).where(Product.organisation_id == organisation_id)
    ).all()
    if not products:
        return None

    candidates = list(products)
    if gsm is not None:
        candidates = [p for p in candidates if p.gsm == gsm]
    if colour:
        c_low = colour.strip().lower()
        candidates = [p for p in candidates if p.colour.strip().lower() == c_low]
    if material:
        m_low = material.strip().lower()
        candidates = [p for p in candidates if m_low in p.material.strip().lower()]
    if product_name and len(candidates) > 1:
        p_low = product_name.strip().lower()
        narrowed = [
            p
            for p in candidates
            if p_low in p.product_name.strip().lower()
            or p.product_name.strip().lower() in p_low
        ]
        if narrowed:
            candidates = narrowed

    if len(candidates) == 1:
        return candidates[0].sku
    return None


def check_stock(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    sku: str,
    size_quantities: dict[str, int],
) -> StockLookupResult:
    """Read-only inventory lookup (never reserves stock); computes shortfalls & alternatives."""
    bind_postgres_tenant_context(session, organisation_id)
    if not size_quantities or any(q <= 0 for q in size_quantities.values()):
        raise ToolValidationError("INVALID_QUANTITIES", "Requested size quantities must be > 0.")

    product = session.scalar(
        select(Product).where(
            Product.organisation_id == organisation_id,
            Product.sku == sku.strip(),
        )
    )
    if product is None:
        raise ToolValidationError("UNKNOWN_SKU", f"SKU '{sku}' not found in this workspace.")

    variants = session.scalars(
        select(Variant).where(
            Variant.organisation_id == organisation_id,
            Variant.product_id == product.id,
        )
    ).all()
    variants_by_size = {v.size.upper(): v for v in variants}

    snaps_by_var: dict[uuid.UUID, InventorySnapshot] = {}
    for snap in session.scalars(
        select(InventorySnapshot)
        .where(InventorySnapshot.organisation_id == organisation_id)
        .order_by(desc(InventorySnapshot.checked_at))
    ):
        snaps_by_var.setdefault(snap.variant_id, snap)

    results: list[StockVariantAvailability] = []
    has_shortfall = False
    for raw_size, req_qty in size_quantities.items():
        norm_size = raw_size.strip().upper()
        var = variants_by_size.get(norm_size)
        if var is None:
            raise ToolValidationError(
                "MISSING_VARIANT",
                f"Size '{norm_size}' is not configured for SKU '{sku}'.",
            )
        snap_row = snaps_by_var.get(var.id)
        if snap_row is None:
            raise ToolValidationError(
                "MISSING_STOCK_SNAPSHOT",
                f"No inventory snapshot available for {sku} size {norm_size}.",
            )
        shortfall = max(0, req_qty - snap_row.available_units)
        if shortfall > 0:
            has_shortfall = True
        results.append(
            StockVariantAvailability(
                sku=product.sku,
                size=norm_size,
                requested_units=req_qty,
                available_units=snap_row.available_units,
                shortfall_units=shortfall,
                warehouse=snap_row.warehouse,
                checked_at=snap_row.checked_at,
            )
        )

    alternatives: list[StockAlternativeSuggestion] = []
    if has_shortfall:
        for var in variants:
            snap_alt = snaps_by_var.get(var.id)
            if snap_alt is not None and snap_alt.available_units > 0:
                alternatives.append(
                    StockAlternativeSuggestion(
                        sku=product.sku,
                        size=var.size,
                        available_units=snap_alt.available_units,
                        warehouse=snap_alt.warehouse,
                    )
                )

    return StockLookupResult(
        sku=product.sku,
        has_shortfall=has_shortfall,
        variants=results,
        alternatives=alternatives,
    )


def get_rate(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    sku: str,
    size_quantities: dict[str, int],
    as_of_time: datetime | None = None,
    discount_code: str | None = None,
) -> RateLookupResult:
    """Resolve approved rate per size; reject expired, unapproved, missing tier, mixed currency."""
    bind_postgres_tenant_context(session, organisation_id)
    check_ts = _as_utc(as_of_time) or datetime.now(UTC)
    if not size_quantities or any(q <= 0 for q in size_quantities.values()):
        raise ToolValidationError("INVALID_QUANTITIES", "Requested size quantities must be > 0.")

    total_units = sum(size_quantities.values())
    product = session.scalar(
        select(Product).where(
            Product.organisation_id == organisation_id,
            Product.sku == sku.strip(),
        )
    )
    if product is None:
        raise ToolValidationError("UNKNOWN_SKU", f"SKU '{sku}' not found in this workspace.")

    variants = session.scalars(
        select(Variant).where(
            Variant.organisation_id == organisation_id,
            Variant.product_id == product.id,
        )
    ).all()
    variants_by_size = {v.size.upper(): v for v in variants}

    all_rates = session.scalars(
        select(RateVersion)
        .where(
            RateVersion.organisation_id == organisation_id,
            RateVersion.variant_id.in_([v.id for v in variants]),
        )
        .order_by(desc(RateVersion.effective_from), desc(RateVersion.created_at))
    ).all()

    rates_by_size: dict[str, RateTierQuote] = {}
    currencies: set[str] = set()

    for raw_size in size_quantities:
        norm_size = raw_size.strip().upper()
        var = variants_by_size.get(norm_size)
        if var is None:
            raise ToolValidationError(
                "MISSING_VARIANT",
                f"Size '{norm_size}' does not exist for SKU '{sku}'.",
            )

        var_rates = [r for r in all_rates if r.variant_id == var.id and r.is_approved]
        if not var_rates:
            raise ToolValidationError(
                "UNAPPROVED_RATE",
                f"No approved rates found for {sku} size {norm_size}.",
            )

        active_time_rates = [
            r
            for r in var_rates
            if (_eff_from := _as_utc(r.effective_from)) is not None
            and _eff_from <= check_ts
            and (r.effective_to is None or (_as_utc(r.effective_to) or check_ts) >= check_ts)
        ]
        if not active_time_rates:
            raise ToolValidationError(
                "EXPIRED_RATE",
                f"Rates for {sku} size {norm_size} are expired or not yet effective.",
            )

        tier_matches = [
            r
            for r in active_time_rates
            if r.min_qty <= total_units and (r.max_qty is None or total_units <= r.max_qty)
        ]
        if not tier_matches:
            raise ToolValidationError(
                "MISSING_QUANTITY_TIER",
                f"No approved rate tier covers {total_units} units for {sku} size {norm_size}.",
            )

        chosen = tier_matches[0]
        # Reject ambiguous active rates with distinct amounts under the same latest effective_from
        competing = [
            r
            for r in tier_matches[1:]
            if r.effective_from == chosen.effective_from
            and r.rate_version == chosen.rate_version
            and r.unit_rate != chosen.unit_rate
        ]
        if competing:
            raise ToolValidationError(
                "AMBIGUOUS_RATE",
                f"Conflicting active rate rules for {sku} size {norm_size}.",
            )

        currencies.add(chosen.currency.upper())
        rates_by_size[norm_size] = RateTierQuote(
            rate_id=chosen.id,
            sku=product.sku,
            size=norm_size,
            unit_rate=chosen.unit_rate,
            currency=chosen.currency.upper(),
            min_qty=chosen.min_qty,
            max_qty=chosen.max_qty,
            rate_version=chosen.rate_version,
            effective_from=chosen.effective_from,
            effective_to=chosen.effective_to,
        )

    if len(currencies) > 1:
        raise ToolValidationError(
            "MIXED_CURRENCY",
            f"Mixed currencies across requested lines ({sorted(currencies)}) are rejected.",
        )

    discount_rate = Decimal("0.00")
    normalized_discount: str | None = None
    if discount_code and discount_code.strip():
        code_upper = discount_code.strip().upper()
        rule = _AUTHORIZED_DISCOUNTS.get(code_upper)
        if rule is None:
            raise ToolValidationError(
                "UNAUTHORIZED_DISCOUNT",
                f"Discount code '{discount_code}' is not an authorized rule.",
            )
        min_units_req, pct = rule
        if total_units < min_units_req:
            raise ToolValidationError(
                "DISCOUNT_MIN_QTY_NOT_MET",
                f"Discount '{code_upper}' requires at least {min_units_req} units.",
            )
        discount_rate = pct
        normalized_discount = code_upper

    return RateLookupResult(
        sku=product.sku,
        currency=next(iter(currencies)),
        total_units=total_units,
        discount_code=normalized_discount,
        discount_rate=discount_rate,
        rates_by_size=rates_by_size,
    )


def calculate_quote(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    sku: str,
    size_quantities: dict[str, int],
    as_of_time: datetime | None = None,
    discount_code: str | None = None,
) -> QuoteCalculationResult:
    """Calculate deterministic Decimal goods quote separating discounts, freight & tax."""
    stock_res = check_stock(
        session,
        organisation_id=organisation_id,
        sku=sku,
        size_quantities=size_quantities,
    )
    rate_res = get_rate(
        session,
        organisation_id=organisation_id,
        sku=sku,
        size_quantities=size_quantities,
        as_of_time=as_of_time,
        discount_code=discount_code,
    )

    avail_by_size = {v.size: v for v in stock_res.variants}
    lines: list[CalculatedLine] = []
    goods_subtotal = Decimal("0.00")
    latest_checked_at = stock_res.variants[0].checked_at

    for raw_size, qty in size_quantities.items():
        norm_size = raw_size.strip().upper()
        avail = avail_by_size[norm_size]
        tier = rate_res.rates_by_size[norm_size]
        line_total = (tier.unit_rate * Decimal(qty)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        goods_subtotal += line_total
        if avail.checked_at > latest_checked_at:
            latest_checked_at = avail.checked_at
        lines.append(
            CalculatedLine(
                sku=sku,
                size=norm_size,
                quantity=qty,
                available_units=avail.available_units,
                shortfall_units=avail.shortfall_units,
                unit_rate=tier.unit_rate,
                line_total=line_total,
                currency=tier.currency,
                rate_version=tier.rate_version,
            )
        )

    goods_subtotal = goods_subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    discount_total = (goods_subtotal * rate_res.discount_rate).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    net_total = (goods_subtotal - discount_total).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return QuoteCalculationResult(
        sku=sku,
        currency=rate_res.currency,
        goods_subtotal=goods_subtotal,
        discount_total=discount_total,
        net_goods_total=net_total,
        stock_checked_at=latest_checked_at,
        has_stock_shortfall=stock_res.has_shortfall,
        alternatives=stock_res.alternatives,
        lines=lines,
    )


class WorkflowToolExecutor:
    """Bounded per-run tool runner logging redacted calls and blocking loops."""

    def __init__(
        self,
        *,
        organisation_id: uuid.UUID,
        workflow_run_id: str,
        ticket_id: uuid.UUID,
        correlation_id: str | None,
        max_tool_calls: int = 6,
        max_identical_calls: int = 2,
    ) -> None:
        self.organisation_id = organisation_id
        self.workflow_run_id = workflow_run_id
        self.ticket_id = ticket_id
        self.correlation_id = correlation_id
        self.max_tool_calls = max_tool_calls
        self.max_identical_calls = max_identical_calls
        self.call_count = 0
        self.error_count = 0
        self._signature_counts: dict[str, int] = {}

    def _begin_call(
        self,
        session: Session,
        tool_name: str,
        raw_args: dict[str, Any],
    ) -> tuple[float, dict[str, Any]]:
        redacted = redact_value(raw_args)
        signature = f"{tool_name}:{json.dumps(redacted, sort_keys=True, default=str)}"
        seen = self._signature_counts.get(signature, 0)
        if seen >= self.max_identical_calls:
            self.error_count += 1
            session.add(
                ToolCall(
                    organisation_id=self.organisation_id,
                    workflow_run_id=self.workflow_run_id,
                    ticket_id=self.ticket_id,
                    correlation_id=self.correlation_id,
                    tool_name=tool_name,
                    redacted_args=redacted,
                    outcome="denied",
                    error_code="TOOL_LOOP_DETECTED",
                    duration_ms=0,
                )
            )
            raise ToolValidationError(
                "TOOL_LOOP_DETECTED",
                (
                    f"Repeated identical call to '{tool_name}' ({seen + 1}x); "
                    "halted and routed to staff."
                ),
            )

        if self.call_count >= self.max_tool_calls:
            self.error_count += 1
            session.add(
                ToolCall(
                    organisation_id=self.organisation_id,
                    workflow_run_id=self.workflow_run_id,
                    ticket_id=self.ticket_id,
                    correlation_id=self.correlation_id,
                    tool_name=tool_name,
                    redacted_args=redacted,
                    outcome="denied",
                    error_code="TOOL_BUDGET_EXCEEDED",
                    duration_ms=0,
                )
            )
            raise ToolValidationError(
                "TOOL_BUDGET_EXCEEDED",
                f"Exceeded maximum tool call budget ({self.max_tool_calls}) for workflow run.",
            )
        self._signature_counts[signature] = seen + 1
        self.call_count += 1
        return time.monotonic(), redacted

    def _finish_call(
        self,
        session: Session,
        *,
        tool_name: str,
        redacted_args: dict[str, Any],
        started_at: float,
        outcome: str,
        error_code: str | None = None,
    ) -> None:
        if outcome != "ok":
            self.error_count += 1
        elapsed_ms = max(1, int((time.monotonic() - started_at) * 1000))
        session.add(
            ToolCall(
                organisation_id=self.organisation_id,
                workflow_run_id=self.workflow_run_id,
                ticket_id=self.ticket_id,
                correlation_id=self.correlation_id,
                tool_name=tool_name,
                redacted_args=redacted_args,
                outcome=outcome,
                error_code=error_code,
                duration_ms=elapsed_ms,
            )
        )

    def run_check_stock(
        self,
        session: Session,
        *,
        sku: str,
        size_quantities: dict[str, int],
    ) -> StockLookupResult:
        t0, rargs = self._begin_call(
            session, "check_stock", {"sku": sku, "size_quantities": size_quantities}
        )
        try:
            res = check_stock(
                session,
                organisation_id=self.organisation_id,
                sku=sku,
                size_quantities=size_quantities,
            )
            self._finish_call(
                session, tool_name="check_stock", redacted_args=rargs, started_at=t0, outcome="ok"
            )
            return res
        except ToolValidationError as exc:
            self._finish_call(
                session,
                tool_name="check_stock",
                redacted_args=rargs,
                started_at=t0,
                outcome="error",
                error_code=exc.code,
            )
            raise

    def run_get_rate(
        self,
        session: Session,
        *,
        sku: str,
        size_quantities: dict[str, int],
        as_of_time: datetime | None = None,
        discount_code: str | None = None,
    ) -> RateLookupResult:
        t0, rargs = self._begin_call(
            session,
            "get_rate",
            {
                "sku": sku,
                "size_quantities": size_quantities,
                "discount_code": discount_code,
            },
        )
        try:
            res = get_rate(
                session,
                organisation_id=self.organisation_id,
                sku=sku,
                size_quantities=size_quantities,
                as_of_time=as_of_time,
                discount_code=discount_code,
            )
            self._finish_call(
                session, tool_name="get_rate", redacted_args=rargs, started_at=t0, outcome="ok"
            )
            return res
        except ToolValidationError as exc:
            self._finish_call(
                session,
                tool_name="get_rate",
                redacted_args=rargs,
                started_at=t0,
                outcome="error",
                error_code=exc.code,
            )
            raise

    def run_calculate_quote(
        self,
        session: Session,
        *,
        sku: str,
        size_quantities: dict[str, int],
        as_of_time: datetime | None = None,
        discount_code: str | None = None,
    ) -> QuoteCalculationResult:
        t0, rargs = self._begin_call(
            session,
            "calculate_quote",
            {
                "sku": sku,
                "size_quantities": size_quantities,
                "discount_code": discount_code,
            },
        )
        try:
            res = calculate_quote(
                session,
                organisation_id=self.organisation_id,
                sku=sku,
                size_quantities=size_quantities,
                as_of_time=as_of_time,
                discount_code=discount_code,
            )
            self._finish_call(
                session,
                tool_name="calculate_quote",
                redacted_args=rargs,
                started_at=t0,
                outcome="ok",
            )
            return res
        except ToolValidationError as exc:
            self._finish_call(
                session,
                tool_name="calculate_quote",
                redacted_args=rargs,
                started_at=t0,
                outcome="error",
                error_code=exc.code,
            )
            raise

    def record_external_tool(
        self,
        session: Session,
        *,
        tool_name: str,
        raw_args: dict[str, Any],
        outcome: str = "ok",
        error_code: str | None = None,
        elapsed_ms: int = 1,
    ) -> None:
        _, rargs = self._begin_call(session, tool_name, raw_args)
        session.add(
            ToolCall(
                organisation_id=self.organisation_id,
                workflow_run_id=self.workflow_run_id,
                ticket_id=self.ticket_id,
                correlation_id=self.correlation_id,
                tool_name=tool_name,
                redacted_args=rargs,
                outcome=outcome,
                error_code=error_code,
                duration_ms=elapsed_ms,
            )
        )
