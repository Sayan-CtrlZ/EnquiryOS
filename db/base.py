"""SQLAlchemy 2.x DeclarativeBase and naming conventions."""

from datetime import UTC, datetime

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp for ORM column defaults."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base ORM class for all EnquiryOS database tables."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
