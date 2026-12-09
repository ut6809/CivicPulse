"""Pytest fixtures providing isolated primary and demo SQLite databases for tests."""

import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Configure test environment before importing app modules
os.environ.setdefault("ADMIN_USERNAME", "admin@civicpulse.local")
os.environ.setdefault("ADMIN_PASSWORD", "TestAdminPass!2026")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault("GEMINI_API_KEY", "")

from backend.database import Base, get_db, get_demo_db
from backend.main import create_app
from backend.services.auth_service import ensure_demo_evaluator, ensure_provisioned_admin
from backend.services.insights_service import get_insights_service
from backend.services.rate_limiter import get_rate_limiter


def _make_session(tmpdir: str, filename: str):
    db_path = Path(tmpdir) / filename
    eng = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(eng, "connect")
    def _pragma(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=eng)
    session_cls = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    return eng, session_cls()


@pytest.fixture()
def db_session():
    """Isolated primary SQLite database session per test function."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng, session = _make_session(tmpdir, "test_live.db")
        ensure_provisioned_admin(session)
        try:
            yield session
        finally:
            session.close()
            eng.dispose()


@pytest.fixture()
def demo_db_session():
    """Isolated demo SQLite database session per test function."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng, session = _make_session(tmpdir, "test_demo.db")
        ensure_demo_evaluator(session)
        try:
            yield session
        finally:
            session.close()
            eng.dispose()


@pytest.fixture()
def client(db_session, demo_db_session):
    """FastAPI TestClient backed by isolated live and demo test DB sessions."""
    app = create_app(run_lifespan=False)

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    def _override_get_demo_db():
        try:
            yield demo_db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_demo_db] = _override_get_demo_db
    get_insights_service().clear_cache()
    get_rate_limiter().reset()
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
