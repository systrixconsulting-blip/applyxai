"""PostgreSQL statement_timeout is applied on connect. SQLite is unchanged."""

import os

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from backend.app.core.config import settings
from backend.app.core.database import build_engine


def test_sqlite_engine_has_no_statement_timeout():
    engine = build_engine("sqlite://")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1
    engine.dispose()


def test_postgres_cancels_a_statement_and_rolls_back():
    url = os.environ.get("TEST_POSTGRES_URL", "")
    if not url.startswith("postgresql"):
        pytest.skip("set TEST_POSTGRES_URL to validate statement_timeout on PostgreSQL")
    previous = settings.DATABASE_STATEMENT_TIMEOUT_MS
    settings.DATABASE_STATEMENT_TIMEOUT_MS = 200
    engine = build_engine(url)
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar() == 1
            with pytest.raises(OperationalError):
                conn.execute(text("SELECT pg_sleep(2)"))
            conn.rollback()
            assert conn.execute(text("SELECT 1")).scalar() == 1
    finally:
        settings.DATABASE_STATEMENT_TIMEOUT_MS = previous
        engine.dispose()
