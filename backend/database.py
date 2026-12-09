"""SQLAlchemy database engines, session management, and isolated demo database."""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""


def _build_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    eng = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )
    if database_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return eng


_settings = get_settings()
engine = _build_engine(_settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

demo_engine = _build_engine(_settings.demo_database_url)
DemoSessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=demo_engine, future=True
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a primary database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_demo_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an isolated demo database session."""
    db = DemoSessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction_scope(db: Session) -> Generator[Session, None, None]:
    """Explicit transactional boundary for multi-step agent writes."""
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def init_db() -> None:
    """Create all database tables in the primary database."""
    from backend.models import tables  # noqa: F401
    Base.metadata.create_all(bind=engine)


def init_demo_db() -> None:
    """Create all database tables in the isolated demo database."""
    from backend.models import tables  # noqa: F401
    Base.metadata.create_all(bind=demo_engine)
