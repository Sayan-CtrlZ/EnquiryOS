"""Request authentication, verified membership derivation, and RLS session binding."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from db.models import Membership, Organisation, User, UserSession
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from apps.api.config import Settings
from apps.api.enquiries.errors import ForbiddenError, UnauthorizedError


@dataclass(frozen=True, slots=True)
class AuthPrincipal:
    """Verified staff caller identity derived exclusively from server session & membership."""

    user_id: uuid.UUID
    organisation_id: uuid.UUID
    organisation_name: str
    email: str
    full_name: str
    role: str
    can_approve_quotes: bool
    session_id: uuid.UUID


def hash_session_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of an opaque session bearer/cookie token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def bind_postgres_tenant_context(session: Session, organisation_id: uuid.UUID) -> None:
    """Bind transaction-local PostgreSQL tenant GUC for RLS policy evaluation."""
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.current_organisation_id', :org_id, true)"),
            {"org_id": str(organisation_id)},
        )


def create_user_session(
    session: Session,
    *,
    user: User,
    membership: Membership,
    ttl_minutes: int,
) -> tuple[str, UserSession]:
    """Create a persistent hardened server-side session and return (raw_token, row)."""
    raw_token = f"eos_{secrets.token_urlsafe(32)}"
    now = datetime.now(UTC)
    row = UserSession(
        user_id=user.id,
        organisation_id=membership.organisation_id,
        token_hash=hash_session_token(raw_token),
        expires_at=now + timedelta(minutes=ttl_minutes),
        last_seen_at=now,
    )
    session.add(row)
    session.flush()
    return raw_token, row


def extract_session_token(
    *,
    authorization_header: str | None,
    cookie_value: str | None,
) -> str | None:
    """Extract session token from Authorization Bearer header or HttpOnly session cookie."""
    if authorization_header:
        parts = authorization_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    if cookie_value and cookie_value.strip():
        return cookie_value.strip()
    return None


def authenticate_token(
    session: Session,
    *,
    raw_token: str | None,
    settings: Settings,
) -> AuthPrincipal:
    """Verify server session, active user, active membership, and bind tenant context."""
    _ = settings
    if not raw_token:
        raise UnauthorizedError("Authentication credentials are required.")

    token_digest = hash_session_token(raw_token)
    sess = session.scalar(select(UserSession).where(UserSession.token_hash == token_digest))
    now = datetime.now(UTC)
    if sess is None or sess.revoked_at is not None or _as_utc(sess.expires_at) <= now:
        raise UnauthorizedError("Session is invalid, expired, or revoked.")

    user = session.get(User, sess.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is disabled or missing.")

    membership = session.scalar(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.organisation_id == sess.organisation_id,
        )
    )
    if membership is None or not membership.is_active:
        raise UnauthorizedError("Workspace membership is inactive or revoked.")

    org = session.get(Organisation, membership.organisation_id)
    if org is None:
        raise UnauthorizedError("Workspace organisation not found.")

    bind_postgres_tenant_context(session, org.id)

    can_approve = membership.can_approve_quotes and membership.role in {"approver", "admin"}
    return AuthPrincipal(
        user_id=user.id,
        organisation_id=org.id,
        organisation_name=org.name,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        can_approve_quotes=can_approve,
        session_id=sess.id,
    )


def revoke_session_by_id(session: Session, session_id: uuid.UUID) -> None:
    """Revoke a specific server-side session immediately."""
    sess = session.get(UserSession, session_id)
    if sess is not None and sess.revoked_at is None:
        sess.revoked_at = datetime.now(UTC)
        session.flush()


def revoke_all_user_sessions(session: Session, user_id: uuid.UUID) -> int:
    """Revoke all active sessions belonging to a user (e.g. on disable/revocation)."""
    sessions = session.scalars(
        select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
    ).all()
    now = datetime.now(UTC)
    for sess in sessions:
        sess.revoked_at = now
    return len(sessions)


def require_roles(principal: AuthPrincipal, allowed_roles: set[str]) -> None:
    """Raise ForbiddenError if caller role is outside the permitted set."""
    if principal.role not in allowed_roles:
        raise ForbiddenError(
            f"Role '{principal.role}' is not permitted to perform this action."
        )


def require_quote_approver(principal: AuthPrincipal) -> None:
    """Require approver privileges (admins require explicitly assigned can_approve_quotes)."""
    if principal.role == "sales_rep":
        raise ForbiddenError("Sales representatives cannot approve or send outbound quotes.")
    if not principal.can_approve_quotes:
        raise ForbiddenError(
            "Quote approval requires Approver role or explicit approval permission."
        )
