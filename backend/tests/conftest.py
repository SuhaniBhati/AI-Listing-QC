"""Shared pytest fixtures using an isolated PostgreSQL schema (test_qc)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure backend/ is on sys.path and MOCK_AI is enabled for tests
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ["MOCK_AI"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app as fastapi_app
import app.models  # noqa: F401

TEST_SCHEMA = "test_qc"

# Create a dedicated test engine that sets search_path to test_qc
test_engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)


@event.listens_for(test_engine, "connect")
def _set_search_path(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute(f"SET search_path TO {TEST_SCHEMA}")
    cursor.close()


TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_schema():
    """Create the isolated test_qc schema and tables once per test session."""
    settings.MOCK_AI = True
    # Use a raw connection without search_path restriction to create the schema
    raw_engine = create_engine(settings.DATABASE_URL)
    with raw_engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TEST_SCHEMA}"))

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    with raw_engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
    raw_engine.dispose()


@pytest.fixture()
def db_session():
    """Provide a clean DB session and clean up all rows after each test."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
        session.close()


@pytest.fixture()
def client(db_session):
    """FastAPI TestClient wired to the isolated test_qc DB session."""
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()


@pytest.fixture()
def sample_listing_text() -> str:
    path = settings.DATA_DIR / "samples" / "NVB-X2-BLK" / "listing.md"
    return path.read_text(encoding="utf-8")


@pytest.fixture()
def sample_spec_dict() -> dict:
    import json
    path = settings.DATA_DIR / "samples" / "NVB-X2-BLK" / "spec_sheet.json"
    return json.loads(path.read_text(encoding="utf-8"))
