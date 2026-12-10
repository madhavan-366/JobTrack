"""SQLAlchemy database engine and session factory."""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine | None:
    """Lazily initialize SQLAlchemy engine when DATABASE_URL is configured."""
    global _engine, _session_factory
    settings = get_settings()
    if not settings.is_database_configured:
        return None

    if _engine is None:
        _engine = create_engine(
            settings.normalized_database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    engine = get_engine()
    if engine is None or _session_factory is None:
        raise RuntimeError("Database is not configured. Set DATABASE_URL in backend/.env.")

    db = _session_factory()
    try:
        yield db
    finally:
        db.close()


def check_database_connectivity() -> tuple[bool, str]:
    """Verify database connectivity without throwing unhandled exceptions."""
    engine = get_engine()
    if engine is None:
        return False, "not_configured"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "connected"
    except SQLAlchemyError as exc:  # pragma: no cover - runtime DB guard
        return False, f"error: {type(exc).__name__}"
