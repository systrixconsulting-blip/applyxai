"""SQLAlchemy engine, session factory, and the FastAPI session dependency."""

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import settings


def build_engine(url: str, echo: bool = False, **engine_kwargs) -> Engine:
    parsed = make_url(url)
    connect_args = {}
    if parsed.get_backend_name() == "sqlite":
        connect_args["check_same_thread"] = False
        # Wait on locks instead of failing login/API with "database is locked" (common on Windows dev).
        connect_args["timeout"] = 60
        if parsed.database and parsed.database != ":memory:":
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        # Avoid a connection pool of concurrent SQLite writers in one process (job search + API).
        from sqlalchemy.pool import NullPool

        engine_kwargs.setdefault("poolclass", NullPool)

    engine = create_engine(url, echo=echo, pool_pre_ping=True, connect_args=connect_args, **engine_kwargs)

    if parsed.get_backend_name() == "postgresql":
        @event.listens_for(engine, "connect")
        def _configure_postgres_connection(dbapi_connection, _record):
            timeout_ms = int(settings.DATABASE_STATEMENT_TIMEOUT_MS or 0)
            if timeout_ms <= 0:
                return
            cursor = dbapi_connection.cursor()
            cursor.execute(f"SET statement_timeout = {timeout_ms}")
            cursor.close()

    if parsed.get_backend_name() == "sqlite":
        @event.listens_for(engine, "connect")
        def _configure_sqlite_connection(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=60000")
            cursor.close()

    return engine


engine = build_engine(settings.DATABASE_URL, echo=settings.DATABASE_ECHO)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
