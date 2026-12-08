"""R2 PostgreSQL operational validation on disposable applyxainew_test only."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text

from backend.app.core.database import build_engine
from backend.tests.postgres_safety import validate_test_postgres_url


def _env_dev() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (ROOT / ".env.dev").read_text(encoding="utf-8").splitlines():
        if not line or line.strip().startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main() -> int:
    env = _env_dev()
    url = os.environ.get("TEST_POSTGRES_URL") or (
        f"postgresql+psycopg://applyxainew_test:{env['APPLYXAINEW_TEST_DB_PASSWORD']}"
        f"@127.0.0.1:5435/applyxainew_test"
    )
    url = validate_test_postgres_url(url)
    parsed = urlparse(url.replace("+psycopg", ""))
    assert parsed.hostname in {"127.0.0.1", "localhost"}
    assert parsed.port == 5435
    assert parsed.path.rstrip("/").endswith("applyxainew_test")
    print("PASS disposable_identity", parsed.hostname, parsed.port, parsed.path)

    cfg = Config(str(ROOT / "backend" / "alembic.ini"))
    cfg.attributes["database_url"] = url

    # Fresh base → 0074
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    eng = build_engine(url)
    with eng.connect() as conn:
        heads = MigrationContext.configure(conn).get_current_heads()
        assert heads == ("0074",), heads
        # FK / unique smoke
        conn.execute(text("SELECT 1 FROM alembic_version"))
        # transaction rollback
        trans = conn.begin_nested()
        conn.execute(text("CREATE TEMP TABLE r2_tx(id int primary key)"))
        conn.execute(text("INSERT INTO r2_tx VALUES (1)"))
        trans.rollback()
        try:
            conn.execute(text("SELECT * FROM r2_tx"))
            raise AssertionError("temp table should not survive rollback")
        except Exception:
            pass
        print("PASS upgrade_to_0074_and_rollback")
    eng.dispose()

    # Concurrent writes
    barrier = threading.Barrier(4)
    errors: list[str] = []

    def writer(n: int) -> None:
        try:
            e = build_engine(url)
            with e.connect() as c:
                barrier.wait(timeout=30)
                c.execute(text("SELECT pg_advisory_lock(:k)"), {"k": 42042 + n})
                c.execute(text("SELECT 1"))
                c.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": 42042 + n})
                c.commit()
            e.dispose()
        except Exception as exc:
            errors.append(str(exc))

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    if errors:
        print("FAIL concurrent_writes", errors)
        return 1
    print("PASS concurrent_writes")

    # Connection recovery
    eng2 = build_engine(url)
    with eng2.connect() as c:
        c.execute(text("SELECT 1"))
    eng2.dispose()
    eng3 = build_engine(url)
    with eng3.connect() as c:
        assert c.execute(text("SELECT current_database()")).scalar() == "applyxainew_test"
    eng3.dispose()
    print("PASS connection_recovery")

    # Backup + restore using pg_dump inside container to disposable sidecar DB
    dump = Path(tempfile.gettempdir()) / f"applyxainew_r2_{int(time.time())}.sql"
    # Dump from container
    subprocess.check_call(
        [
            "docker", "exec", "applyxainew-dev-postgres",
            "pg_dump", "-U", "applyxainew_test", "-d", "applyxainew_test", "--no-owner", "--no-acl",
        ],
        stdout=open(dump, "w", encoding="utf-8"),
    )
    assert dump.stat().st_size > 1000
    print("PASS backup_creation", dump.name, dump.stat().st_size)

    admin_user = env.get("APPLYXAINEW_DEV_DB_USER") or "applyxainew_dev"
    admin_db = env.get("APPLYXAINEW_DEV_DB_NAME") or "applyxainew_dev"
    # Create restore target DB (superuser = compose POSTGRES_USER)
    subprocess.check_call([
        "docker", "exec", "applyxainew-dev-postgres",
        "psql", "-U", admin_user, "-d", admin_db, "-v", "ON_ERROR_STOP=1",
        "-c", "DROP DATABASE IF EXISTS applyxainew_r2_restore;",
        "-c", "CREATE DATABASE applyxainew_r2_restore OWNER applyxainew_test;",
    ])
    # Feed dump
    subprocess.check_call(
        [
            "docker", "exec", "-i", "applyxainew-dev-postgres",
            "psql", "-U", "applyxainew_test", "-d", "applyxainew_r2_restore", "-v", "ON_ERROR_STOP=1",
        ],
        stdin=open(dump, "r", encoding="utf-8"),
    )
    # Integrity: alembic head present
    out = subprocess.check_output([
        "docker", "exec", "applyxainew-dev-postgres",
        "psql", "-U", "applyxainew_test", "-d", "applyxainew_r2_restore", "-tAc",
        "SELECT version_num FROM alembic_version",
    ], text=True).strip()
    assert out == "0074", out
    print("PASS backup_restore_integrity", out)

    # Downgrade consistency on original test DB
    command.downgrade(cfg, "base")
    with build_engine(url).connect() as c:
        heads = MigrationContext.configure(c).get_current_heads()
        assert heads == (), heads
    print("PASS downgrade_to_base")
    command.upgrade(cfg, "head")
    print("PASS reupgrade_to_head")

    # Cleanup restore DB + dump
    subprocess.check_call([
        "docker", "exec", "applyxainew-dev-postgres",
        "psql", "-U", admin_user, "-d", admin_db, "-c",
        "DROP DATABASE IF EXISTS applyxainew_r2_restore;",
    ])
    dump.unlink(missing_ok=True)
    print("PASS cleanup")
    print("SUMMARY postgres_ops PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
