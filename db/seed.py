"""Idempotent Module 02/03 database seeding from Module 01 fixtures and staff identities."""

import hashlib
import uuid
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.quotes.catalog import load_catalog
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from db.models import (
    InventorySnapshot,
    Membership,
    Organisation,
    PilotControl,
    PilotIssue,
    Product,
    RateVersion,
    User,
    Variant,
    WorkspaceFile,
)

DEFAULT_ORGANISATION_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
DEFAULT_SALES_REP_ID = uuid.UUID("22222222-2222-4222-8222-222222222221")
DEFAULT_APPROVER_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")
DEFAULT_ADMIN_ID = uuid.UUID("22222222-2222-4222-8222-222222222223")
DEFAULT_SAMPLE_FILE_ID = uuid.UUID("33333333-3333-4333-8333-333333333331")


def _upsert_staff_and_membership(
    session: Session,
    *,
    user_id: uuid.UUID,
    organisation_id: uuid.UUID,
    email: str,
    full_name: str,
    role: str,
    can_approve_quotes: bool,
    hashed_dev_pw: str | None,
) -> None:
    user = session.get(User, user_id)
    if user is None:
        user = User(
            id=user_id,
            organisation_id=organisation_id,
            email=email,
            full_name=full_name,
            role=role,
            password_hash=hashed_dev_pw or "",
            session_version=1,
            is_active=True,
        )
        session.add(user)
        session.flush()
    elif not user.password_hash and hashed_dev_pw:
        user.password_hash = hashed_dev_pw
        session.flush()

    membership = session.scalar(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.organisation_id == organisation_id,
        )
    )
    if membership is None:
        session.add(
            Membership(
                user_id=user_id,
                organisation_id=organisation_id,
                role=role,
                can_approve_quotes=can_approve_quotes,
                is_active=True,
            )
        )


def seed_default_workspace(
    session: Session,
    products_csv_path: Path,
    *,
    dev_password: str | None = "enquiryos-dev-pass",
) -> None:
    """Seed the default organisation, staff accounts, memberships, catalog, and sample file."""
    org = session.get(Organisation, DEFAULT_ORGANISATION_ID)
    if org is None:
        org = Organisation(
            id=DEFAULT_ORGANISATION_ID,
            slug="default-textile-co",
            name="Default Textile Co.",
            default_timezone="Asia/Dubai",
            retention_days=365,
            external_sends_enabled=False,
        )
        session.add(org)
        session.flush()

    hashed_pw = hash_password(dev_password) if dev_password else None
    _upsert_staff_and_membership(
        session,
        user_id=DEFAULT_SALES_REP_ID,
        organisation_id=DEFAULT_ORGANISATION_ID,
        email="rep@enquiryos.local",
        full_name="Amina Patel",
        role="sales_rep",
        can_approve_quotes=False,
        hashed_dev_pw=hashed_pw,
    )
    _upsert_staff_and_membership(
        session,
        user_id=DEFAULT_APPROVER_ID,
        organisation_id=DEFAULT_ORGANISATION_ID,
        email="lead@enquiryos.local",
        full_name="Tariq Al-Mansoor",
        role="approver",
        can_approve_quotes=True,
        hashed_dev_pw=hashed_pw,
    )
    _upsert_staff_and_membership(
        session,
        user_id=DEFAULT_ADMIN_ID,
        organisation_id=DEFAULT_ORGANISATION_ID,
        email="admin@enquiryos.local",
        full_name="Nadia Al-Hashimi",
        role="admin",
        can_approve_quotes=False,
        hashed_dev_pw=hashed_pw,
    )
    session.flush()

    catalog_rows = load_catalog(products_csv_path)
    products_by_sku: dict[str, Product] = {
        p.sku: p
        for p in session.scalars(
            select(Product).where(Product.organisation_id == DEFAULT_ORGANISATION_ID)
        )
    }
    variants_by_key: dict[tuple[uuid.UUID, str], Variant] = {
        (v.product_id, v.size): v
        for v in session.scalars(
            select(Variant).where(Variant.organisation_id == DEFAULT_ORGANISATION_ID)
        )
    }
    snapshot_keys = {
        (s.variant_id, s.checked_at)
        for s in session.scalars(
            select(InventorySnapshot).where(
                InventorySnapshot.organisation_id == DEFAULT_ORGANISATION_ID
            )
        )
    }
    rate_keys = {
        (r.variant_id, r.rate_version)
        for r in session.scalars(
            select(RateVersion).where(RateVersion.organisation_id == DEFAULT_ORGANISATION_ID)
        )
    }

    for row in catalog_rows:
        product = products_by_sku.get(row.sku)
        if product is None:
            product = Product(
                organisation_id=DEFAULT_ORGANISATION_ID,
                sku=row.sku,
                product_name=row.product_name,
                colour=row.colour,
                material=row.material,
                gsm=row.gsm,
            )
            session.add(product)
            session.flush()
            products_by_sku[row.sku] = product

        variant = variants_by_key.get((product.id, row.size))
        if variant is None:
            variant = Variant(
                organisation_id=DEFAULT_ORGANISATION_ID,
                product_id=product.id,
                size=row.size,
            )
            session.add(variant)
            session.flush()
            variants_by_key[(product.id, row.size)] = variant

        if (variant.id, row.stock_checked_at) not in snapshot_keys:
            session.add(
                InventorySnapshot(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    variant_id=variant.id,
                    available_units=row.available_units,
                    warehouse=row.warehouse,
                    checked_at=row.stock_checked_at,
                )
            )
            snapshot_keys.add((variant.id, row.stock_checked_at))

        if (variant.id, row.rate_version) not in rate_keys:
            session.add(
                RateVersion(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    variant_id=variant.id,
                    min_qty=1,
                    max_qty=None,
                    unit_rate=row.unit_rate,
                    currency=row.currency,
                    rate_version=row.rate_version,
                    is_approved=True,
                )
            )
            rate_keys.add((variant.id, row.rate_version))

    if session.get(WorkspaceFile, DEFAULT_SAMPLE_FILE_ID) is None:
        sample_body = (
            "Default Textile Co. Standard Packaging & Freight Terms (v1)\n"
            "- Goods quotes cover manufacturing cost ex-warehouse.\n"
            "- Freight, customs, and VAT are confirmed per delivery schedule.\n"
        )
        session.add(
            WorkspaceFile(
                id=DEFAULT_SAMPLE_FILE_ID,
                organisation_id=DEFAULT_ORGANISATION_ID,
                ticket_id=None,
                uploaded_by=DEFAULT_ADMIN_ID,
                filename="standard-quote-terms.txt",
                content_type="text/plain",
                byte_size=len(sample_body.encode("utf-8")),
                sha256=hashlib.sha256(sample_body.encode("utf-8")).hexdigest(),
                storage_key=f"org/{DEFAULT_ORGANISATION_ID}/standard-quote-terms.txt",
                inline_content=sample_body,
            )
        )

    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.current_organisation_id', :oid, true)"),
            {"oid": str(DEFAULT_ORGANISATION_ID)},
        )

    if (
        session.scalar(
            select(PilotControl).where(PilotControl.organisation_id == DEFAULT_ORGANISATION_ID)
        )
        is None
    ):
        session.add(
            PilotControl(
                organisation_id=DEFAULT_ORGANISATION_ID,
                rollout_stage="shadow",
                kill_switch_active=True,
                retention_policy_json={
                    "messages_days": 365,
                    "audio_days": 90,
                    "files_days": 365,
                    "logs_days": 365,
                    "backups_days": 30,
                },
                approved_providers_json=[
                    {
                        "provider": "PostgreSQL + pgvector (Private DB)",
                        "purpose": "System of record for tickets, quotes, audit & embeddings",
                        "data_sent": "Structured entities, credentials hash, chunk vectors",
                        "raw_pii_restricted": True,
                        "retention_term": "365 days default",
                    }
                ],
            )
        )

    existing_issue_keys = set(
        session.scalars(
            select(PilotIssue.issue_key).where(
                PilotIssue.organisation_id == DEFAULT_ORGANISATION_ID
            )
        ).all()
    )
    baseline_issues = [
        (
            "PLT-001",
            "Complete 3-5 textile supplier interviews & matched voice-to-quote time study",
            "medium",
            "ux",
            "Pilot Product Lead",
            "product_owner",
        ),
        (
            "PLT-002",
            "Provision CUDA PyTorch / pretrained encoder before enabling intent router",
            "low",
            "ops",
            "ML Engineering Lead",
            "ml_owner",
        ),
    ]
    for key, title, sev, cat, owner_name, owner_role in baseline_issues:
        if key not in existing_issue_keys:
            session.add(
                PilotIssue(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    issue_key=key,
                    title=title,
                    severity=sev,
                    category=cat,
                    owner_name=owner_name,
                    owner_role=owner_role,
                    status="open",
                    trigger_revert=False,
                )
            )

    session.commit()
