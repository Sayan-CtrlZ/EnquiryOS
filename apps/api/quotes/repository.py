"""Database catalog and rate repository scoped strictly by organisation_id."""

import uuid

from db.models import InventorySnapshot, Product, RateVersion, Variant
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from apps.api.auth.schemas import TenantRateRecord
from apps.api.quotes.schemas import CatalogProductRow


def load_catalog_from_db(
    session: Session,
    organisation_id: uuid.UUID,
) -> list[CatalogProductRow]:
    """Load latest approved rates and inventory snapshots per variant for an organisation."""
    variants_with_products = session.execute(
        select(Product, Variant)
        .join(Variant, Variant.product_id == Product.id)
        .where(
            Product.organisation_id == organisation_id,
            Variant.organisation_id == organisation_id,
        )
        .order_by(Product.sku, Variant.size)
    ).all()

    snapshots_by_variant: dict[uuid.UUID, InventorySnapshot] = {}
    for snap in session.scalars(
        select(InventorySnapshot)
        .where(InventorySnapshot.organisation_id == organisation_id)
        .order_by(desc(InventorySnapshot.checked_at))
    ):
        snapshots_by_variant.setdefault(snap.variant_id, snap)

    rates_by_variant: dict[uuid.UUID, RateVersion] = {}
    for rate_row in session.scalars(
        select(RateVersion)
        .where(
            RateVersion.organisation_id == organisation_id,
            RateVersion.is_approved.is_(True),
        )
        .order_by(desc(RateVersion.effective_from), desc(RateVersion.created_at))
    ):
        rates_by_variant.setdefault(rate_row.variant_id, rate_row)

    rows: list[CatalogProductRow] = []
    for product, variant in variants_with_products:
        snapshot = snapshots_by_variant.get(variant.id)
        rate = rates_by_variant.get(variant.id)
        if snapshot is None or rate is None:
            continue

        rows.append(
            CatalogProductRow(
                sku=product.sku,
                product_name=product.product_name,
                colour=product.colour,
                material=product.material,
                gsm=product.gsm,
                size=variant.size,
                available_units=snapshot.available_units,
                unit_rate=rate.unit_rate,
                currency=rate.currency,
                rate_version=rate.rate_version,
                stock_checked_at=snapshot.checked_at,
                warehouse=snapshot.warehouse,
            )
        )
    return rows


def list_tenant_rates(
    session: Session,
    organisation_id: uuid.UUID,
) -> list[TenantRateRecord]:
    """Return approved rates strictly owned by caller's organisation."""
    stmt = (
        select(RateVersion, Variant, Product)
        .join(Variant, RateVersion.variant_id == Variant.id)
        .join(Product, Variant.product_id == Product.id)
        .where(
            RateVersion.organisation_id == organisation_id,
            Variant.organisation_id == organisation_id,
            Product.organisation_id == organisation_id,
        )
        .order_by(Product.sku, Variant.size, desc(RateVersion.created_at))
    )
    rows = session.execute(stmt).all()
    return [
        TenantRateRecord(
            id=rate.id,
            sku=product.sku,
            product_name=product.product_name,
            size=variant.size,
            min_qty=rate.min_qty,
            max_qty=rate.max_qty,
            unit_rate=rate.unit_rate,
            currency=rate.currency,
            rate_version=rate.rate_version,
            is_approved=rate.is_approved,
            effective_from=rate.effective_from,
        )
        for rate, variant, product in rows
    ]


def get_tenant_rate(
    session: Session,
    organisation_id: uuid.UUID,
    rate_id: uuid.UUID,
) -> TenantRateRecord | None:
    """Return a single rate only if owned by caller's organisation."""
    stmt = (
        select(RateVersion, Variant, Product)
        .join(Variant, RateVersion.variant_id == Variant.id)
        .join(Product, Variant.product_id == Product.id)
        .where(
            RateVersion.id == rate_id,
            RateVersion.organisation_id == organisation_id,
            Variant.organisation_id == organisation_id,
            Product.organisation_id == organisation_id,
        )
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    rate, variant, product = row
    return TenantRateRecord(
        id=rate.id,
        sku=product.sku,
        product_name=product.product_name,
        size=variant.size,
        min_qty=rate.min_qty,
        max_qty=rate.max_qty,
        unit_rate=rate.unit_rate,
        currency=rate.currency,
        rate_version=rate.rate_version,
        is_approved=rate.is_approved,
        effective_from=rate.effective_from,
    )
