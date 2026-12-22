"""FastAPI dependencies for DB sessions, authentication, and correlation IDs."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from apps.api.auth.context import (
    AuthPrincipal,
    authenticate_token,
    extract_session_token,
    require_roles,
)
from apps.api.config import Settings


def get_settings_dep(request: Request) -> Settings:
    """Return runtime Settings stored on FastAPI app.state."""
    settings: Settings = request.app.state.settings
    return settings


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session bound to the FastAPI app state."""
    factory: sessionmaker[Session] = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(get_db_session)]
RuntimeSettings = Annotated[Settings, Depends(get_settings_dep)]


def get_correlation_id_dep(request: Request) -> str | None:
    """Return request correlation ID set by middleware."""
    corr = getattr(request.state, "correlation_id", None)
    return corr if isinstance(corr, str) and corr else None


CorrelationId = Annotated[str | None, Depends(get_correlation_id_dep)]


def get_current_principal(
    request: Request,
    db: DbSession,
    settings: RuntimeSettings,
) -> AuthPrincipal:
    """Authenticate caller from Bearer token or HttpOnly cookie, failing on revocation."""
    token = extract_session_token(
        authorization_header=request.headers.get("Authorization"),
        cookie_value=request.cookies.get(settings.session_cookie_name),
    )
    return authenticate_token(db, raw_token=token, settings=settings)


CurrentPrincipal = Annotated[AuthPrincipal, Depends(get_current_principal)]


def get_admin_principal(principal: CurrentPrincipal) -> AuthPrincipal:
    """Require Administrator role in active workspace."""
    require_roles(principal, {"admin"})
    return principal


AdminPrincipal = Annotated[AuthPrincipal, Depends(get_admin_principal)]
