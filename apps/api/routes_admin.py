"""Tenant-isolated rates, protected files, staff RBAC admin, policies & audit routes."""

import hashlib
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, cast

from db.models import (
    AuditEvent,
    InventorySnapshot,
    Membership,
    Organisation,
    Product,
    RateVersion,
    Ticket,
    User,
    Variant,
    WorkspaceFile,
)
from fastapi import APIRouter, Query, status
from sqlalchemy import desc, select

from apps.api.auth.audit import record_audit_event, redact_value
from apps.api.auth.context import (
    bind_postgres_tenant_context,
    require_roles,
    revoke_all_user_sessions,
)
from apps.api.auth.dependencies import (
    AdminPrincipal,
    CorrelationId,
    CurrentPrincipal,
    DbSession,
)
from apps.api.auth.passwords import hash_password
from apps.api.auth.schemas import (
    AdminStaffMember,
    AuditEventRecord,
    CreateRateRequest,
    CreateStaffRequest,
    OrganisationPolicyResponse,
    StaffRole,
    TenantRateRecord,
    UpdatePolicyRequest,
    UpdateStaffRequest,
    WorkspaceFileCreateRequest,
    WorkspaceFileDownloadResponse,
    WorkspaceFileSummary,
)
from apps.api.enquiries.decision import DEFAULT_REQUIRED_FIELDS
from apps.api.enquiries.errors import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from apps.api.quotes.repository import get_tenant_rate, list_tenant_rates
from apps.api.workspace.reminders import DEFAULT_WORKING_DAYS

router = APIRouter(prefix="/v1", tags=["module03"])


@router.get("/rates", response_model=list[TenantRateRecord])
def list_rates(
    principal: CurrentPrincipal,
    db: DbSession,
) -> list[TenantRateRecord]:
    """Return approved rates strictly owned by caller's verified organisation."""
    return list_tenant_rates(db, principal.organisation_id)


@router.get("/rates/{rate_id}", response_model=TenantRateRecord)
def get_rate(
    rate_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
) -> TenantRateRecord:
    """Retrieve a single rate record only if owned by caller's organisation."""
    record = get_tenant_rate(db, principal.organisation_id, rate_id)
    if record is None:
        raise NotFoundError(f"Rate {rate_id} not found.")
    return record


@router.get("/files", response_model=list[WorkspaceFileSummary])
def list_files(
    principal: CurrentPrincipal,
    db: DbSession,
    ticket_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[WorkspaceFileSummary]:
    """List protected files scoped strictly to caller's organisation (and assigned tickets)."""
    stmt = (
        select(WorkspaceFile)
        .where(WorkspaceFile.organisation_id == principal.organisation_id)
        .order_by(desc(WorkspaceFile.created_at))
    )
    if ticket_id is not None:
        stmt = stmt.where(WorkspaceFile.ticket_id == ticket_id)
    files = db.scalars(stmt).all()

    allowed_ticket_ids: set[uuid.UUID] | None = None
    if principal.role == "sales_rep":
        allowed_ticket_ids = set(
            db.scalars(
                select(Ticket.id).where(
                    Ticket.organisation_id == principal.organisation_id,
                    Ticket.owner_id == principal.user_id,
                )
            ).all()
        )

    result: list[WorkspaceFileSummary] = []
    for f in files:
        if (
            allowed_ticket_ids is not None
            and f.ticket_id is not None
            and f.ticket_id not in allowed_ticket_ids
        ):
            continue
        result.append(
            WorkspaceFileSummary(
                id=f.id,
                ticket_id=f.ticket_id,
                filename=f.filename,
                content_type=f.content_type,
                byte_size=f.byte_size,
                sha256=f.sha256,
                created_at=f.created_at,
            )
        )
    return result


@router.post("/files", response_model=WorkspaceFileSummary, status_code=status.HTTP_201_CREATED)
def upload_workspace_file(
    payload: WorkspaceFileCreateRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> WorkspaceFileSummary:
    """Persist a private workspace file scoped to caller's verified organisation."""
    if payload.ticket_id is not None:
        ticket = db.get(Ticket, payload.ticket_id)
        if ticket is None or ticket.organisation_id != principal.organisation_id:
            raise NotFoundError(f"Ticket {payload.ticket_id} not found.")
        if principal.role == "sales_rep" and ticket.owner_id != principal.user_id:
            raise ForbiddenError("Sales representatives cannot attach files to unassigned tickets.")

    encoded = payload.content.encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    record = WorkspaceFile(
        organisation_id=principal.organisation_id,
        ticket_id=payload.ticket_id,
        uploaded_by=principal.user_id,
        filename=payload.filename.strip(),
        content_type=payload.content_type.strip(),
        byte_size=len(encoded),
        sha256=digest,
        storage_key=f"org/{principal.organisation_id}/{uuid.uuid4().hex}-{payload.filename.strip()}",
        inline_content=payload.content,
    )
    db.add(record)
    db.flush()
    record_audit_event(
        db,
        organisation_id=principal.organisation_id,
        actor_user_id=principal.user_id,
        actor_role=principal.role,
        actor_type="human",
        event_type="file.uploaded",
        resource_type="workspace_file",
        resource_id=str(record.id),
        ticket_id=payload.ticket_id,
        correlation_id=correlation_id,
        diff_summary={
            "filename": record.filename,
            "byte_size": record.byte_size,
            "sha256": record.sha256,
        },
    )
    db.commit()
    db.refresh(record)
    return WorkspaceFileSummary(
        id=record.id,
        ticket_id=record.ticket_id,
        filename=record.filename,
        content_type=record.content_type,
        byte_size=record.byte_size,
        sha256=record.sha256,
        created_at=record.created_at,
    )


@router.get("/files/{file_id}/download", response_model=WorkspaceFileDownloadResponse)
def download_workspace_file(
    file_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> WorkspaceFileDownloadResponse:
    """Download private file contents after strict tenant and ticket ownership checks."""
    record = db.scalar(
        select(WorkspaceFile).where(
            WorkspaceFile.id == file_id,
            WorkspaceFile.organisation_id == principal.organisation_id,
        )
    )
    if record is None:
        raise NotFoundError(f"File {file_id} not found.")

    if record.ticket_id is not None and principal.role == "sales_rep":
        ticket = db.get(Ticket, record.ticket_id)
        if ticket is None or ticket.owner_id != principal.user_id:
            raise ForbiddenError(
                "Sales representatives cannot download files for unassigned tickets."
            )

    record_audit_event(
        db,
        organisation_id=principal.organisation_id,
        actor_user_id=principal.user_id,
        actor_role=principal.role,
        actor_type="human",
        event_type="file.downloaded",
        resource_type="workspace_file",
        resource_id=str(record.id),
        ticket_id=record.ticket_id,
        correlation_id=correlation_id,
        diff_summary={"filename": record.filename},
    )
    db.commit()
    return WorkspaceFileDownloadResponse(
        id=record.id,
        filename=record.filename,
        content_type=record.content_type,
        sha256=record.sha256,
        content=record.inline_content or "",
    )


@router.get("/admin/users", response_model=list[AdminStaffMember])
def list_staff(
    admin: AdminPrincipal,
    db: DbSession,
) -> list[AdminStaffMember]:
    """List workspace staff accounts and roles (Administrator only)."""
    rows = db.execute(
        select(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.organisation_id == admin.organisation_id)
        .order_by(User.created_at)
    ).all()
    return [
        AdminStaffMember(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=cast(StaffRole, m.role),
            can_approve_quotes=m.can_approve_quotes,
            is_active=u.is_active and m.is_active,
            created_at=u.created_at,
        )
        for u, m in rows
    ]


@router.post("/admin/users", response_model=AdminStaffMember, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: CreateStaffRequest,
    admin: AdminPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> AdminStaffMember:
    """Create a staff member inside the admin's organisation."""
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise ConflictError("A user with this email already exists.")

    can_approve = (
        payload.can_approve_quotes
        if payload.can_approve_quotes is not None
        else (payload.role == "approver")
    )
    if payload.role == "sales_rep" and can_approve:
        raise DomainValidationError("Sales representatives cannot hold quote approval permission.")

    user = User(
        organisation_id=admin.organisation_id,
        email=email,
        full_name=payload.full_name,
        role=payload.role,
        password_hash=hash_password(payload.password),
        session_version=1,
        is_active=True,
    )
    db.add(user)
    db.flush()

    membership = Membership(
        user_id=user.id,
        organisation_id=admin.organisation_id,
        role=payload.role,
        can_approve_quotes=can_approve,
        is_active=True,
    )
    db.add(membership)

    record_audit_event(
        db,
        organisation_id=admin.organisation_id,
        actor_user_id=admin.user_id,
        actor_role=admin.role,
        actor_type="human",
        event_type="access.user_created",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=correlation_id,
        diff_summary={
            "role": payload.role,
            "can_approve_quotes": can_approve,
        },
    )
    db.commit()
    db.refresh(user)
    return AdminStaffMember(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=cast(StaffRole, membership.role),
        can_approve_quotes=membership.can_approve_quotes,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.patch("/admin/users/{user_id}", response_model=AdminStaffMember)
def update_staff_user(
    user_id: uuid.UUID,
    payload: UpdateStaffRequest,
    admin: AdminPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> AdminStaffMember:
    """Update role, approval flag, or active status; revokes sessions on disable."""
    row = db.execute(
        select(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .where(
            User.id == user_id,
            Membership.organisation_id == admin.organisation_id,
        )
    ).first()
    if row is None:
        raise NotFoundError(f"User {user_id} not found.")

    user, membership = row
    diff: dict[str, Any] = {}

    if payload.full_name is not None and payload.full_name.strip() != user.full_name:
        user.full_name = payload.full_name.strip()
        diff["full_name_updated"] = True

    if payload.role is not None and payload.role != membership.role:
        diff["old_role"] = membership.role
        diff["new_role"] = payload.role
        membership.role = payload.role
        user.role = payload.role
        if payload.role == "sales_rep":
            membership.can_approve_quotes = False

    if payload.can_approve_quotes is not None:
        if membership.role == "sales_rep" and payload.can_approve_quotes:
            raise DomainValidationError(
                "Sales representatives cannot be granted quote approval permission."
            )
        if membership.can_approve_quotes != payload.can_approve_quotes:
            diff["old_can_approve_quotes"] = membership.can_approve_quotes
            diff["new_can_approve_quotes"] = payload.can_approve_quotes
            membership.can_approve_quotes = payload.can_approve_quotes

    revoked_count = 0
    currently_active = user.is_active and membership.is_active
    if payload.is_active is not None and payload.is_active != currently_active:
        diff["old_is_active"] = currently_active
        diff["new_is_active"] = payload.is_active
        user.is_active = payload.is_active
        membership.is_active = payload.is_active
        user.session_version += 1
        if not payload.is_active:
            revoked_count = revoke_all_user_sessions(db, user.id)
            diff["sessions_revoked"] = revoked_count

    record_audit_event(
        db,
        organisation_id=admin.organisation_id,
        actor_user_id=admin.user_id,
        actor_role=admin.role,
        actor_type="human",
        event_type="access.user_updated",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=correlation_id,
        diff_summary=diff,
    )
    db.commit()
    return AdminStaffMember(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=cast(StaffRole, membership.role),
        can_approve_quotes=membership.can_approve_quotes,
        is_active=user.is_active and membership.is_active,
        created_at=user.created_at,
    )


@router.post(
    "/admin/products",
    response_model=TenantRateRecord,
    status_code=status.HTTP_201_CREATED,
)
def upsert_product_rate(
    payload: CreateRateRequest,
    admin: AdminPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> TenantRateRecord:
    """Create a tenant-scoped product variant, snapshot, and rate version (Admin only)."""
    bind_postgres_tenant_context(db, admin.organisation_id)
    product = db.scalar(
        select(Product).where(
            Product.organisation_id == admin.organisation_id,
            Product.sku == payload.sku.strip(),
        )
    )
    if product is None:
        product = Product(
            organisation_id=admin.organisation_id,
            sku=payload.sku.strip(),
            product_name=payload.product_name.strip(),
            colour=payload.colour.strip(),
            material=payload.material.strip(),
            gsm=payload.gsm,
        )
        db.add(product)
        db.flush()

    variant = db.scalar(
        select(Variant).where(
            Variant.organisation_id == admin.organisation_id,
            Variant.product_id == product.id,
            Variant.size == payload.size.strip().upper(),
        )
    )
    if variant is None:
        variant = Variant(
            organisation_id=admin.organisation_id,
            product_id=product.id,
            size=payload.size.strip().upper(),
        )
        db.add(variant)
        db.flush()

    now = datetime.now(UTC)
    db.add(
        InventorySnapshot(
            organisation_id=admin.organisation_id,
            variant_id=variant.id,
            available_units=payload.available_units,
            warehouse=payload.warehouse.strip(),
            checked_at=now,
        )
    )
    rate = RateVersion(
        organisation_id=admin.organisation_id,
        variant_id=variant.id,
        min_qty=payload.min_qty,
        max_qty=payload.max_qty,
        unit_rate=Decimal(str(payload.unit_rate)),
        currency=payload.currency.strip().upper(),
        rate_version=payload.rate_version.strip(),
        is_approved=True,
    )
    db.add(rate)
    db.flush()

    record_audit_event(
        db,
        organisation_id=admin.organisation_id,
        actor_user_id=admin.user_id,
        actor_role=admin.role,
        actor_type="human",
        event_type="catalog.rate_created",
        resource_type="rate_version",
        resource_id=str(rate.id),
        correlation_id=correlation_id,
        diff_summary={
            "sku": product.sku,
            "size": variant.size,
            "unit_rate": str(rate.unit_rate),
            "currency": rate.currency,
            "rate_version": rate.rate_version,
        },
    )
    db.commit()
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


@router.get("/admin/policies", response_model=OrganisationPolicyResponse)
def get_policies(
    admin: AdminPrincipal,
    db: DbSession,
) -> OrganisationPolicyResponse:
    """Return workspace retention and integration policy settings (Administrator only)."""
    org = db.get(Organisation, admin.organisation_id)
    if org is None:
        raise NotFoundError("Organisation not found.")
    return OrganisationPolicyResponse(
        organisation_id=org.id,
        organisation_name=org.name,
        default_timezone=org.default_timezone,
        retention_days=org.retention_days,
        external_sends_enabled=org.external_sends_enabled,
        required_fields=list(org.required_fields_json or DEFAULT_REQUIRED_FIELDS),
        reminder_delay_business_days=org.reminder_delay_business_days,
        working_days=list(org.working_days_json or DEFAULT_WORKING_DAYS),
        auto_send_reminders=org.auto_send_reminders,
    )


@router.patch("/admin/policies", response_model=OrganisationPolicyResponse)
def update_policies(
    payload: UpdatePolicyRequest,
    admin: AdminPrincipal,
    db: DbSession,
    correlation_id: CorrelationId,
) -> OrganisationPolicyResponse:
    """Update retention, required fields, reminder calendar & safety policies."""
    org = db.get(Organisation, admin.organisation_id)
    if org is None:
        raise NotFoundError("Organisation not found.")

    diff: dict[str, Any] = {}
    if (
        payload.default_timezone is not None
        and payload.default_timezone.strip() != org.default_timezone
    ):
        diff["old_timezone"] = org.default_timezone
        org.default_timezone = payload.default_timezone.strip()
        diff["new_timezone"] = org.default_timezone
    if payload.retention_days is not None and payload.retention_days != org.retention_days:
        diff["old_retention_days"] = org.retention_days
        org.retention_days = payload.retention_days
        diff["new_retention_days"] = org.retention_days
    if (
        payload.external_sends_enabled is not None
        and payload.external_sends_enabled != org.external_sends_enabled
    ):
        diff["old_external_sends_enabled"] = org.external_sends_enabled
        org.external_sends_enabled = payload.external_sends_enabled
        diff["new_external_sends_enabled"] = org.external_sends_enabled
    if payload.required_fields is not None:
        valid_set = set(DEFAULT_REQUIRED_FIELDS)
        cleaned_req = [f for f in payload.required_fields if f in valid_set]
        if not cleaned_req:
            raise DomainValidationError("At least one valid required field must remain selected.")
        org.required_fields_json = cleaned_req
        diff["required_fields"] = cleaned_req
    if (
        payload.reminder_delay_business_days is not None
        and payload.reminder_delay_business_days != org.reminder_delay_business_days
    ):
        org.reminder_delay_business_days = payload.reminder_delay_business_days
        diff["reminder_delay_business_days"] = payload.reminder_delay_business_days
    if payload.working_days is not None:
        cleaned_days = sorted({d for d in payload.working_days if 0 <= d <= 6})
        if not cleaned_days:
            raise DomainValidationError("At least one working day (0-6) must be enabled.")
        org.working_days_json = cleaned_days
        diff["working_days"] = cleaned_days

    record_audit_event(
        db,
        organisation_id=admin.organisation_id,
        actor_user_id=admin.user_id,
        actor_role=admin.role,
        actor_type="human",
        event_type="policy.updated",
        resource_type="organisation",
        resource_id=str(org.id),
        correlation_id=correlation_id,
        diff_summary=diff,
    )
    db.commit()
    return OrganisationPolicyResponse(
        organisation_id=org.id,
        organisation_name=org.name,
        default_timezone=org.default_timezone,
        retention_days=org.retention_days,
        external_sends_enabled=org.external_sends_enabled,
        required_fields=list(org.required_fields_json or DEFAULT_REQUIRED_FIELDS),
        reminder_delay_business_days=org.reminder_delay_business_days,
        working_days=list(org.working_days_json or DEFAULT_WORKING_DAYS),
        auto_send_reminders=org.auto_send_reminders,
    )


@router.get("/audit-events", response_model=list[AuditEventRecord])
def list_audit_events(
    principal: CurrentPrincipal,
    db: DbSession,
    ticket_id: Annotated[uuid.UUID | None, Query()] = None,
    event_type: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[AuditEventRecord]:
    """Return redacted audit trail strictly within caller's organisation (Approver & Admin)."""
    require_roles(principal, {"approver", "admin"})

    stmt = (
        select(AuditEvent)
        .where(AuditEvent.organisation_id == principal.organisation_id)
        .order_by(desc(AuditEvent.created_at))
        .limit(limit)
    )
    if ticket_id is not None:
        stmt = stmt.where(AuditEvent.ticket_id == ticket_id)
    if event_type:
        stmt = stmt.where(AuditEvent.event_type == event_type)

    events = db.scalars(stmt).all()
    return [
        AuditEventRecord(
            id=ev.id,
            actor_user_id=ev.actor_user_id,
            actor_role=ev.actor_role,
            actor_type=ev.actor_type,
            event_type=ev.event_type,
            resource_type=ev.resource_type,
            resource_id=ev.resource_id,
            ticket_id=ev.ticket_id,
            correlation_id=ev.correlation_id,
            diff_summary=redact_value(ev.diff_summary) if ev.diff_summary is not None else None,
            created_at=ev.created_at,
        )
        for ev in events
    ]
