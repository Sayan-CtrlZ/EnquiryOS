"""Catalog overview, rate history & CSV validation preview/commit for Module 07."""

import csv
import io
import uuid
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from db.models import InventorySnapshot, Product, RateVersion, Variant
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import AuthPrincipal, bind_postgres_tenant_context
from apps.api.enquiries.errors import DomainValidationError
from apps.api.workflow.tools import _AUTHORIZED_DISCOUNTS
from apps.api.workspace.schemas import (
    AuthorizedDiscountRule,
    CatalogOverviewResponse,
    CatalogProductOverview,
    CatalogRateHistoryEntry,
    CatalogVariantOverview,
    CsvImportCommitResponse,
    CsvImportPreviewResponse,
    CsvImportPreviewRow,
)

_REQUIRED_CSV_COLUMNS: tuple[str, ...] = (
    "sku",
    "product_name",
    "colour",
    "material",
    "gsm",
    "size",
    "available_units",
    "unit_rate",
    "currency",
    "rate_version",
)


def get_catalog_overview(
    session: Session,
    *,
    organisation_id: uuid.UUID,
) -> CatalogOverviewResponse:
    """Return full product variants, stock timestamps, quantity breaks, and rate history."""
    bind_postgres_tenant_context(session, organisation_id)

    products = list(
        session.scalars(
            select(Product)
            .where(Product.organisation_id == organisation_id)
            .order_by(Product.sku)
        ).all()
    )
    variants = list(
        session.scalars(
            select(Variant)
            .where(Variant.organisation_id == organisation_id)
            .order_by(Variant.size)
        ).all()
    )
    snapshots = list(
        session.scalars(
            select(InventorySnapshot)
            .where(InventorySnapshot.organisation_id == organisation_id)
            .order_by(desc(InventorySnapshot.checked_at))
        ).all()
    )
    rates = list(
        session.scalars(
            select(RateVersion)
            .where(RateVersion.organisation_id == organisation_id)
            .order_by(desc(RateVersion.effective_from), desc(RateVersion.created_at))
        ).all()
    )

    latest_snap: dict[uuid.UUID, InventorySnapshot] = {}
    for s in snapshots:
        latest_snap.setdefault(s.variant_id, s)

    rates_by_variant: dict[uuid.UUID, list[RateVersion]] = {}
    for r in rates:
        rates_by_variant.setdefault(r.variant_id, []).append(r)

    variants_by_product: dict[uuid.UUID, list[Variant]] = {}
    for v in variants:
        variants_by_product.setdefault(v.product_id, []).append(v)

    product_items: list[CatalogProductOverview] = []
    for p in products:
        v_items: list[CatalogVariantOverview] = []
        for v in variants_by_product.get(p.id, []):
            snap = latest_snap.get(v.id)
            v_rates = rates_by_variant.get(v.id, [])
            active_rate = next((r for r in v_rates if r.is_approved), None)
            v_items.append(
                CatalogVariantOverview(
                    variant_id=v.id,
                    size=v.size,
                    available_units=snap.available_units if snap else 0,
                    warehouse=snap.warehouse if snap else None,
                    stock_checked_at=snap.checked_at if snap else None,
                    current_rate=active_rate.unit_rate if active_rate else None,
                    currency=active_rate.currency if active_rate else None,
                    current_rate_version=active_rate.rate_version if active_rate else None,
                    rate_history=[
                        CatalogRateHistoryEntry(
                            id=r.id,
                            unit_rate=r.unit_rate,
                            currency=r.currency,
                            min_qty=r.min_qty,
                            max_qty=r.max_qty,
                            rate_version=r.rate_version,
                            effective_from=r.effective_from,
                            effective_to=r.effective_to,
                            is_approved=r.is_approved,
                        )
                        for r in v_rates
                    ],
                )
            )
        product_items.append(
            CatalogProductOverview(
                product_id=p.id,
                sku=p.sku,
                product_name=p.product_name,
                colour=p.colour,
                material=p.material,
                gsm=p.gsm,
                variants=v_items,
            )
        )

    discount_rules = [
        AuthorizedDiscountRule(
            code=code,
            min_qty=min_qty,
            discount_pct=f"{(pct * Decimal('100')):.0f}%",
        )
        for code, (min_qty, pct) in sorted(_AUTHORIZED_DISCOUNTS.items())
    ]
    return CatalogOverviewResponse(products=product_items, discount_rules=discount_rules)


def parse_and_validate_catalog_csv(csv_content: str) -> CsvImportPreviewResponse:
    """Validate CSV catalogue rows deterministically before committing any database writes."""
    cleaned = csv_content.strip()
    if not cleaned:
        raise DomainValidationError("CSV content cannot be empty.")

    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise DomainValidationError("CSV header row is missing.")

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing_cols = [col for col in _REQUIRED_CSV_COLUMNS if col not in normalized_headers]
    if missing_cols:
        raise DomainValidationError(
            f"CSV missing required column(s): {', '.join(missing_cols)}."
        )

    preview_rows: list[CsvImportPreviewRow] = []
    valid_count = 0
    error_count = 0

    for idx, raw in enumerate(reader, start=1):
        row = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in raw.items() if k}
        errors: list[str] = []

        sku = row.get("sku", "")
        product_name = row.get("product_name", "")
        colour = row.get("colour", "")
        material = row.get("material", "")
        size = row.get("size", "").upper()
        currency = row.get("currency", "USD").upper()
        rate_version = row.get("rate_version", "")
        warehouse = row.get("warehouse", "") or "Main Warehouse"

        if not sku:
            errors.append("sku is required")
        if not product_name:
            errors.append("product_name is required")
        if not colour:
            errors.append("colour is required")
        if not material:
            errors.append("material is required")
        if not size:
            errors.append("size is required")
        if len(currency) != 3 or not currency.isalpha():
            errors.append("currency must be a 3-letter ISO code")
        if not rate_version:
            errors.append("rate_version is required")

        gsm_val: int | None = None
        try:
            gsm_val = int(row.get("gsm", ""))
            if gsm_val <= 0 or gsm_val > 2000:
                errors.append("gsm must be between 1 and 2000")
        except ValueError:
            errors.append("gsm must be a positive integer")

        avail_val: int | None = None
        try:
            avail_val = int(row.get("available_units", ""))
            if avail_val < 0:
                errors.append("available_units cannot be negative")
        except ValueError:
            errors.append("available_units must be an integer")

        rate_val: Decimal | None = None
        try:
            rate_val = Decimal(row.get("unit_rate", ""))
            if rate_val <= Decimal("0"):
                errors.append("unit_rate must be > 0")
        except (InvalidOperation, ValueError):
            errors.append("unit_rate must be a valid decimal number")

        min_qty = 1
        raw_min = row.get("min_qty", "")
        if raw_min:
            try:
                min_qty = int(raw_min)
                if min_qty < 1:
                    errors.append("min_qty must be >= 1")
            except ValueError:
                errors.append("min_qty must be an integer")

        max_qty: int | None = None
        raw_max = row.get("max_qty", "")
        if raw_max:
            try:
                max_qty = int(raw_max)
                if max_qty < min_qty:
                    errors.append("max_qty must be >= min_qty")
            except ValueError:
                errors.append("max_qty must be an integer")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            error_count += 1

        preview_rows.append(
            CsvImportPreviewRow(
                row_number=idx,
                valid=is_valid,
                errors=errors,
                sku=sku,
                product_name=product_name,
                colour=colour,
                material=material,
                gsm=gsm_val,
                size=size,
                available_units=avail_val,
                unit_rate=rate_val,
                currency=currency,
                min_qty=min_qty,
                max_qty=max_qty,
                rate_version=rate_version,
                warehouse=warehouse,
            )
        )

    if not preview_rows:
        raise DomainValidationError("CSV contains headers only and zero data rows.")

    return CsvImportPreviewResponse(
        total_rows=len(preview_rows),
        valid_count=valid_count,
        error_count=error_count,
        can_commit=(error_count == 0 and valid_count > 0),
        rows=preview_rows,
    )


def commit_catalog_csv(
    session: Session,
    *,
    csv_content: str,
    admin: AuthPrincipal,
    correlation_id: str | None = None,
) -> CsvImportCommitResponse:
    """Validate and atomically import catalog CSV products, snapshots & rate versions."""
    preview = parse_and_validate_catalog_csv(csv_content)
    if not preview.can_commit:
        first_err = next((r for r in preview.rows if not r.valid), None)
        reason = (
            f"Row {first_err.row_number}: {', '.join(first_err.errors)}"
            if first_err
            else "CSV contains invalid rows."
        )
        raise DomainValidationError(
            f"Catalog CSV validation failed ({reason}). Fix errors before committing."
        )

    bind_postgres_tenant_context(session, admin.organisation_id)
    now = datetime.now(UTC)

    products_upserted = 0
    variants_upserted = 0
    rates_created = 0

    for item in preview.rows:
        assert item.gsm is not None
        assert item.available_units is not None
        assert item.unit_rate is not None

        product = session.scalar(
            select(Product).where(
                Product.organisation_id == admin.organisation_id,
                Product.sku == item.sku,
            )
        )
        if product is None:
            product = Product(
                organisation_id=admin.organisation_id,
                sku=item.sku,
                product_name=item.product_name,
                colour=item.colour,
                material=item.material,
                gsm=item.gsm,
            )
            session.add(product)
            session.flush()
            products_upserted += 1
        else:
            product.product_name = item.product_name
            product.colour = item.colour
            product.material = item.material
            product.gsm = item.gsm

        variant = session.scalar(
            select(Variant).where(
                Variant.organisation_id == admin.organisation_id,
                Variant.product_id == product.id,
                Variant.size == item.size,
            )
        )
        if variant is None:
            variant = Variant(
                organisation_id=admin.organisation_id,
                product_id=product.id,
                size=item.size,
            )
            session.add(variant)
            session.flush()
            variants_upserted += 1

        session.add(
            InventorySnapshot(
                organisation_id=admin.organisation_id,
                variant_id=variant.id,
                available_units=item.available_units,
                warehouse=item.warehouse,
                checked_at=now,
            )
        )
        session.add(
            RateVersion(
                organisation_id=admin.organisation_id,
                variant_id=variant.id,
                min_qty=item.min_qty,
                max_qty=item.max_qty,
                unit_rate=item.unit_rate,
                currency=item.currency,
                rate_version=item.rate_version,
                effective_from=now,
                is_approved=True,
            )
        )
        rates_created += 1

    record_audit_event(
        session,
        organisation_id=admin.organisation_id,
        actor_user_id=admin.user_id,
        actor_role=admin.role,
        actor_type="human",
        event_type="catalog.csv_imported",
        resource_type="catalog",
        resource_id=f"rows:{len(preview.rows)}",
        correlation_id=correlation_id,
        diff_summary={
            "imported_rows": len(preview.rows),
            "products_upserted": products_upserted,
            "variants_upserted": variants_upserted,
            "rates_created": rates_created,
        },
    )
    session.commit()
    return CsvImportCommitResponse(
        imported_rows=len(preview.rows),
        products_upserted=products_upserted,
        variants_upserted=variants_upserted,
        rates_created=rates_created,
    )
