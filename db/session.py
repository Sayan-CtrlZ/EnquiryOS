"""SQLAlchemy engine and session factory helpers."""

from collections.abc import Generator
from typing import Any

from apps.api.config import normalize_database_url
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy 2.x Engine for PostgreSQL or SQLite test runs."""
    normalized_url = normalize_database_url(database_url)
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if normalized_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_recycle"] = 300
    return create_engine(normalized_url, **kwargs)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the provided engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def session_scope(
    session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Yield a database session and ensure clean close on exit."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
