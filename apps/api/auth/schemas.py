"""Pydantic v2 request and response schemas for Module 03 auth, RBAC, files, rates & audit."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from apps.api.quotes.schemas import DecimalStr

StaffRole = Literal["sales_rep", "approver", "admin"]


class LoginRequest(BaseModel):
    """Credentials for POST /v1/auth/login."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, value: str) -> str:
        return value.strip().lower()


class OrganisationSummary(BaseModel):
    """Authenticated workspace summary."""

    id: uuid.UUID
    slug: str
    name: str
    default_timezone: str


class MembershipSummary(BaseModel):
    """Authenticated staff membership and role flags."""

    role: StaffRole
    can_approve_quotes: bool
    is_active: bool


class AuthUserSummary(BaseModel):
    """Non-sensitive authenticated user profile."""

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool


class AuthSessionResponse(BaseModel):
    """Session state returned by login and GET /v1/auth/me."""

    user: AuthUserSummary
    organisation: OrganisationSummary
    membership: MembershipSummary
    access_token: str | None = None
    capabilities: list[str] = []


class AdminStaffMember(BaseModel):
    """Staff member entry visible to workspace Administrators."""

    id: uuid.UUID
    email: str
    full_name: str
    role: StaffRole
    can_approve_quotes: bool
    is_active: bool
    created_at: datetime


class CreateStaffRequest(BaseModel):
    """Payload for POST /v1/admin/users."""

    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    role: StaffRole = "sales_rep"
    can_approve_quotes: bool | None = None

    @field_validator("email", "full_name")
    @classmethod
    def _strip(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class UpdateStaffRequest(BaseModel):
    """Payload for PATCH /v1/admin/users/{user_id}."""

    role: StaffRole | None = None
    can_approve_quotes: bool | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)


class OrganisationPolicyResponse(BaseModel):
    """Workspace retention, required fields, reminder calendar, and safety policies."""

    organisation_id: uuid.UUID
    organisation_name: str
    default_timezone: str
    retention_days: int
    external_sends_enabled: bool
    required_fields: list[str]
    reminder_delay_business_days: int
    working_days: list[int]
    auto_send_reminders: bool


class UpdatePolicyRequest(BaseModel):
    """Payload for PATCH /v1/admin/policies."""

    default_timezone: str | None = Field(default=None, min_length=1, max_length=64)
    retention_days: int | None = Field(default=None, ge=7, le=3650)
    external_sends_enabled: bool | None = None
    required_fields: list[str] | None = None
    reminder_delay_business_days: int | None = Field(default=None, ge=1, le=30)
    working_days: list[int] | None = None


class CreateRateRequest(BaseModel):
    """Admin endpoint payload to add a variant + rate version inside current workspace."""

    sku: str = Field(min_length=1, max_length=64)
    product_name: str = Field(min_length=1, max_length=160)
    colour: str = Field(min_length=1, max_length=80)
    material: str = Field(min_length=1, max_length=120)
    gsm: int = Field(gt=0, le=2000)
    size: str = Field(min_length=1, max_length=16)
    available_units: int = Field(ge=0)
    unit_rate: DecimalStr
    currency: str = Field(default="USD", min_length=3, max_length=3)
    rate_version: str = Field(min_length=1, max_length=64)
    warehouse: str = Field(default="Main Warehouse", min_length=1, max_length=80)
    min_qty: int = Field(default=1, ge=1)
    max_qty: int | None = Field(default=None, ge=1)


class TenantRateRecord(BaseModel):
    """Tenant-scoped rate version summary."""

    id: uuid.UUID
    sku: str
    product_name: str
    size: str
    min_qty: int = 1
    max_qty: int | None = None
    unit_rate: DecimalStr
    currency: str
    rate_version: str
    is_approved: bool
    effective_from: datetime | None = None


class WorkspaceFileCreateRequest(BaseModel):
    """Create a protected tenant file record cleanly."""

    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(default="text/plain", min_length=3, max_length=120)
    content: str = Field(min_length=1, max_length=200000)
    ticket_id: uuid.UUID | None = None


class WorkspaceFileSummary(BaseModel):
    """Protected file metadata scoped to caller's organisation."""

    id: uuid.UUID
    ticket_id: uuid.UUID | None = None
    filename: str
    content_type: str
    byte_size: int
    sha256: str
    created_at: datetime


class WorkspaceFileDownloadResponse(BaseModel):
    """Authorized file download response."""

    id: uuid.UUID
    filename: str
    content_type: str
    sha256: str
    content: str


class AuditEventRecord(BaseModel):
    """Redacted audit log entry returned by GET /v1/audit-events."""

    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_role: str
    actor_type: str
    event_type: str
    resource_type: str
    resource_id: str
    ticket_id: uuid.UUID | None = None
    correlation_id: str | None = None
    diff_summary: dict[str, Any] | None = None
    created_at: datetime
