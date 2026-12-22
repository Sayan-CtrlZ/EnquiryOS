"""Authentication and verified session endpoints (/v1/auth/*)."""

from typing import cast

from db.models import Membership, Organisation, User
from fastapi import APIRouter, Response
from sqlalchemy import select

from apps.api.auth.audit import record_audit_event
from apps.api.auth.context import (
    AuthPrincipal,
    bind_postgres_tenant_context,
    create_user_session,
    revoke_session_by_id,
)
from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.auth.passwords import verify_password
from apps.api.auth.schemas import (
    AuthSessionResponse,
    AuthUserSummary,
    LoginRequest,
    MembershipSummary,
    OrganisationSummary,
    StaffRole,
)
from apps.api.enquiries.errors import UnauthorizedError

router = APIRouter(prefix="/v1/auth", tags=["auth"])


def _capabilities_for(role: str, can_approve_quotes: bool) -> list[str]:
    caps: list[str] = ["files:read", "rates:read"]
    if role == "sales_rep":
        caps.extend(["tickets:read_assigned", "tickets:edit", "quotes:draft"])
    elif role in {"approver", "admin"}:
        caps.extend(["tickets:read_all", "tickets:edit", "quotes:draft", "audit:read"])
    if can_approve_quotes and role in {"approver", "admin"}:
        caps.extend(["quotes:approve", "quotes:send"])
    if role == "admin":
        caps.append("admin:manage")
    return caps


def _build_session_response(
    *,
    principal_or_user: AuthPrincipal | User,
    org: Organisation,
    role: str,
    can_approve: bool,
    membership_active: bool,
    user_active: bool,
    access_token: str | None = None,
) -> AuthSessionResponse:
    if isinstance(principal_or_user, AuthPrincipal):
        uid = principal_or_user.user_id
        email = principal_or_user.email
        full_name = principal_or_user.full_name
    else:
        uid = principal_or_user.id
        email = principal_or_user.email
        full_name = principal_or_user.full_name

    return AuthSessionResponse(
        user=AuthUserSummary(
            id=uid,
            email=email,
            full_name=full_name,
            is_active=user_active,
        ),
        organisation=OrganisationSummary(
            id=org.id,
            slug=org.slug,
            name=org.name,
            default_timezone=org.default_timezone,
        ),
        membership=MembershipSummary(
            role=cast(StaffRole, role),
            can_approve_quotes=can_approve,
            is_active=membership_active,
        ),
        access_token=access_token,
        capabilities=_capabilities_for(role, can_approve),
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> AuthSessionResponse:
    """Authenticate credentials via hardened server session cookie and bearer token."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise UnauthorizedError("Invalid email or password.")

    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.organisation_id == user.organisation_id,
            Membership.is_active.is_(True),
        )
    )
    if membership is None:
        raise UnauthorizedError("Workspace membership is disabled.")

    org = db.get(Organisation, membership.organisation_id)
    if org is None:
        raise UnauthorizedError("Workspace organisation not found.")

    bind_postgres_tenant_context(db, org.id)
    raw_token, _ = create_user_session(
        db,
        user=user,
        membership=membership,
        ttl_minutes=settings.access_token_ttl_minutes,
    )
    can_approve = membership.can_approve_quotes and membership.role in {"approver", "admin"}
    record_audit_event(
        db,
        organisation_id=org.id,
        actor_user_id=user.id,
        actor_role=membership.role,
        actor_type="human",
        event_type="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        correlation_id=correlation_id,
        diff_summary={"role": membership.role, "can_approve_quotes": can_approve},
    )
    db.commit()

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=settings.access_token_ttl_minutes * 60,
        path="/",
    )
    return _build_session_response(
        principal_or_user=user,
        org=org,
        role=membership.role,
        can_approve=can_approve,
        membership_active=membership.is_active,
        user_active=user.is_active,
        access_token=raw_token,
    )


@router.post("/logout")
def logout(
    response: Response,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> dict[str, str]:
    """Immediately revoke caller's server-side session and clear cookie."""
    bind_postgres_tenant_context(db, principal.organisation_id)
    revoke_session_by_id(db, principal.session_id)
    record_audit_event(
        db,
        organisation_id=principal.organisation_id,
        actor_user_id=principal.user_id,
        actor_role=principal.role,
        actor_type="human",
        event_type="auth.logout",
        resource_type="user_session",
        resource_id=str(principal.session_id),
        correlation_id=correlation_id,
        diff_summary={"revoked": True},
    )
    db.commit()
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"status": "logged_out"}


@router.get("/me", response_model=AuthSessionResponse)
def get_me(
    principal: CurrentPrincipal,
    db: DbSession,
) -> AuthSessionResponse:
    """Return verified caller identity, active workspace, and role capabilities."""
    org = db.get(Organisation, principal.organisation_id)
    if org is None:
        raise UnauthorizedError("Workspace organisation not found.")
    return _build_session_response(
        principal_or_user=principal,
        org=org,
        role=principal.role,
        can_approve=principal.can_approve_quotes,
        membership_active=True,
        user_active=True,
        access_token=None,
    )
