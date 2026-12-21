"""SQLAlchemy 2.x database setup supporting SQLite (default) and PostgreSQL."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import settings


def _normalize_db_url(url: str) -> str:
    # Render/Supabase occasionally supply legacy `postgres://` URLs; SQLAlchemy 2.x requires `postgresql://`.
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def _make_engine(url: str):
    norm_url = _normalize_db_url(url)
    connect_args = {"check_same_thread": False} if norm_url.startswith("sqlite") else {}
    return create_engine(norm_url, connect_args=connect_args, pool_pre_ping=True, future=True)


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Create all tables if they do not exist.

    MVP choice: using `Base.metadata.create_all` rather than Alembic keeps
    fresh-clone setup zero-config for SQLite and PostgreSQL. Documented in README.
    """
    from backend.app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
