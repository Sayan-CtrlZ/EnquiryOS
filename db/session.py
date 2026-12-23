"""SQLAlchemy engine and session factory helpers."""

from collections.abc import Generator
from typing import Any

from apps.api.config import normalize_database_url
from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool


def create_db_engine(
    database_url: str,
    *,
    pool_size: int = 10,
    max_overflow: int = 20,
    pool_timeout: float = 30.0,
    use_nullpool: bool = False,
) -> Engine:
    """Create a configured SQLAlchemy 2.x Engine for PostgreSQL or SQLite test runs."""
    normalized_url = normalize_database_url(database_url)
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if normalized_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15.0}
    elif use_nullpool:
        kwargs["poolclass"] = NullPool
    else:
        kwargs["pool_recycle"] = 300
        kwargs["pool_size"] = pool_size
        kwargs["max_overflow"] = max_overflow
        kwargs["pool_timeout"] = pool_timeout
    engine = create_engine(normalized_url, **kwargs)
    if normalized_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn: Any, _rec: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA busy_timeout=15000")
            cursor.close()

    return engine


def get_pool_status(bind: Engine | Connection) -> dict[str, int | str]:
    """Inspect SQLAlchemy connection pool utilization safely across SQLite and PostgreSQL."""
    engine = bind.engine if isinstance(bind, Connection) else bind
    pool = engine.pool
    return {
        "pool_class": type(pool).__name__,
        "size": int(getattr(pool, "size", lambda: 0)()),
        "checked_in": int(getattr(pool, "checkedin", lambda: 0)()),
        "checked_out": int(getattr(pool, "checkedout", lambda: 0)()),
        "overflow": int(getattr(pool, "overflow", lambda: 0)()),
    }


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
