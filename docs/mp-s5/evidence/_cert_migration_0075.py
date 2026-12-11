"""Disposable PostgreSQL certification for Alembic 0075. No stamps; no Pro DB."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from backend.tests.postgres_safety import validate_test_postgres_url  # noqa: E402

REQUIRED = {
    "ai_workers",
    "ai_workflows",
    "ai_tasks",
    "ai_task_dependencies",
    "ai_task_attempts",
    "ai_audit_events",
}


def main() -> None:
    url = validate_test_postgres_url(os.environ.get("TEST_POSTGRES_URL", ""))
    cfg = Config(str(ROOT / "backend" / "alembic.ini"))
    cfg.attributes["database_url"] = url
    engine = create_engine(url)

    def version() -> str | None:
        insp = inspect(engine)
        if not insp.has_table("alembic_version"):
            return None
        with engine.connect() as conn:
            row = conn.execute(text("SELECT version_num FROM alembic_version")).fetchone()
        return row[0] if row else None

    def tables() -> set[str]:
        return set(inspect(engine).get_table_names())

    print("1) fresh base -> 0075")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "0075")
    assert version() == "0075", version()
    assert REQUIRED <= tables(), tables() & REQUIRED
    print("PASS")

    print("2) downgrade 0075 -> 0074")
    command.downgrade(cfg, "0074")
    assert version() == "0074", version()
    assert not (REQUIRED & tables()), REQUIRED & tables()
    print("PASS")

    print("3) upgrade 0074 -> 0075")
    command.upgrade(cfg, "0075")
    assert version() == "0075", version()
    assert REQUIRED <= tables()
    print("PASS")

    print("4) re-upgrade head (idempotent)")
    command.upgrade(cfg, "head")
    assert version() == "0075", version()
    print("PASS head=", version())

    print("5) FK columns present on ai_tasks / ai_workflows")
    cols = {c["name"] for c in inspect(engine).get_columns("ai_tasks")}
    for need in ("candidate_user_id", "workflow_id", "worker_id", "idempotency_key", "status"):
        assert need in cols, need
    print("PASS")

    engine.dispose()
    print("MIGRATION_0075_CERT_OK")


if __name__ == "__main__":
    main()
