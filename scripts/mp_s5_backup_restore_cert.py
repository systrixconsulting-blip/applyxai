#!/usr/bin/env python3
"""MP5-R04: disposable PostgreSQL backup/restore certification (never touches applyxainew_dev)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "mp-s5" / "evidence"
EVIDENCE.mkdir(parents=True, exist_ok=True)

PGHOST = os.environ.get("PGHOST", "127.0.0.1")
PGPORT = os.environ.get("PGPORT", "5435")
PGUSER = os.environ.get("PGUSER") or os.environ.get("APPLYXAINEW_TEST_DB_USER", "applyxainew_test")
PGPASSWORD = os.environ.get("PGPASSWORD") or os.environ.get("APPLYXAINEW_TEST_DB_PASSWORD", "")
SOURCE_DB = os.environ.get("MP_S5_BACKUP_SOURCE_DB", "applyxainew_test")
RESTORE_DB = os.environ.get("MP_S5_BACKUP_RESTORE_DB", "applyxainew_restore_cert")
DUMP_PATH = EVIDENCE / "mp_s5_full_backup.dump"
DOCKER_PG = os.environ.get("MP_S5_PG_CONTAINER", "applyxainew-dev-postgres")


def env() -> dict[str, str]:
    out = dict(os.environ)
    out["PGPASSWORD"] = PGPASSWORD
    return out


def use_docker() -> bool:
    return shutil.which("psql") is None and shutil.which("docker") is not None


def run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    print("+", " ".join([("PGPASSWORD=***" if c.startswith("PGPASSWORD=") else c) for c in cmd]))
    return subprocess.run(cmd, env=env(), text=True, capture_output=True, check=check)


def psql(db: str, sql: str) -> str:
    if use_docker():
        r = run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={PGPASSWORD}", DOCKER_PG,
                "psql", "-U", PGUSER, "-d", db, "-v", "ON_ERROR_STOP=1", "-t", "-A", "-c", sql,
            ]
        )
    else:
        r = run(["psql", "-h", PGHOST, "-p", PGPORT, "-U", PGUSER, "-d", db, "-v", "ON_ERROR_STOP=1", "-t", "-A", "-c", sql])
    return (r.stdout or "").strip()


def ensure_not_dev(name: str) -> None:
    if name.lower() in {"applyxainew_dev", "postgres", "template0", "template1"}:
        raise SystemExit(f"Refusing to operate on protected database: {name}")


def main() -> int:
    ensure_not_dev(SOURCE_DB)
    ensure_not_dev(RESTORE_DB)
    report: dict = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "source_db": SOURCE_DB,
        "restore_db": RESTORE_DB,
        "host": f"{PGHOST}:{PGPORT}",
        "via_docker": use_docker(),
        "thresholds": {
            "require_alembic_match": True,
            "require_fk_ok": True,
            "require_table_count_match": True,
            "never_overwrite_dev": True,
        },
    }

    try:
        rev = psql(SOURCE_DB, "SELECT version_num FROM alembic_version")
    except subprocess.CalledProcessError as exc:
        report["error"] = f"source DB unavailable: {(exc.stderr or '')[:500]}"
        (EVIDENCE / "backup_restore_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(report["error"], file=sys.stderr)
        return 2

    report["source_alembic"] = rev
    table_count = int(psql(SOURCE_DB, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))
    report["source_table_count"] = table_count
    report["source_user_count_before_seed"] = int(psql(SOURCE_DB, "SELECT count(*) FROM users") or "0")

    t0 = time.perf_counter()
    if DUMP_PATH.exists():
        DUMP_PATH.unlink()

    if use_docker():
        container_dump = "/tmp/mp_s5_full_backup.dump"
        run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={PGPASSWORD}", DOCKER_PG,
                "pg_dump", "-U", PGUSER, "-Fc", "-f", container_dump, SOURCE_DB,
            ]
        )
        run(["docker", "cp", f"{DOCKER_PG}:{container_dump}", str(DUMP_PATH)])
    else:
        run(["pg_dump", "-h", PGHOST, "-p", PGPORT, "-U", PGUSER, "-Fc", "-f", str(DUMP_PATH), SOURCE_DB])
    report["backup_duration_sec"] = round(time.perf_counter() - t0, 3)
    report["backup_bytes"] = DUMP_PATH.stat().st_size

    # Recreate disposable restore DB as postgres superuser inside container
    admin_user = os.environ.get("APPLYXAINEW_DEV_DB_USER", "applyxainew_dev")
    admin_pw = os.environ.get("APPLYXAINEW_DEV_DB_PASSWORD", PGPASSWORD)
    if use_docker():
        run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={admin_pw}", DOCKER_PG,
                "psql", "-U", admin_user, "-d", "postgres", "-c",
                f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{RESTORE_DB}' AND pid <> pg_backend_pid();",
            ],
            check=False,
        )
        run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={admin_pw}", DOCKER_PG,
                "psql", "-U", admin_user, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {RESTORE_DB};",
            ]
        )
        run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={admin_pw}", DOCKER_PG,
                "psql", "-U", admin_user, "-d", "postgres", "-c",
                f"CREATE DATABASE {RESTORE_DB} OWNER {PGUSER};",
            ]
        )
        container_dump = "/tmp/mp_s5_full_backup.dump"
        run(["docker", "cp", str(DUMP_PATH), f"{DOCKER_PG}:{container_dump}"])
        t1 = time.perf_counter()
        run(
            [
                "docker", "exec", "-e", f"PGPASSWORD={PGPASSWORD}", DOCKER_PG,
                "pg_restore", "-U", PGUSER, "-d", RESTORE_DB, "--clean", "--if-exists", container_dump,
            ],
            check=False,
        )
    else:
        run(["psql", "-h", PGHOST, "-p", PGPORT, "-U", admin_user, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {RESTORE_DB}"])
        run(["psql", "-h", PGHOST, "-p", PGPORT, "-U", admin_user, "-d", "postgres", "-c", f"CREATE DATABASE {RESTORE_DB} OWNER {PGUSER}"])
        t1 = time.perf_counter()
        run(["pg_restore", "-h", PGHOST, "-p", PGPORT, "-U", PGUSER, "-d", RESTORE_DB, "--clean", "--if-exists", str(DUMP_PATH)], check=False)
    report["restore_duration_sec"] = round(time.perf_counter() - t1, 3)

    restore_rev = psql(RESTORE_DB, "SELECT version_num FROM alembic_version")
    restore_tables = int(psql(RESTORE_DB, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))
    restore_users = int(psql(RESTORE_DB, "SELECT count(*) FROM users") or "0")
    orphan_tasks = int(
        psql(
            RESTORE_DB,
            "SELECT count(*) FROM ai_tasks t LEFT JOIN users u ON u.id = t.candidate_user_id WHERE u.id IS NULL",
        )
        or "0"
    )
    ledger_rows = int(psql(RESTORE_DB, "SELECT count(*) FROM ai_shared_execution_ledger") or "0")
    try:
        cover_rows = int(psql(RESTORE_DB, "SELECT count(*) FROM ai_cover_letter_documents") or "0")
    except Exception:
        cover_rows = 0

    report.update(
        {
            "restore_alembic": restore_rev,
            "restore_table_count": restore_tables,
            "restore_user_count": restore_users,
            "orphan_tasks": orphan_tasks,
            "ledger_rows": ledger_rows,
            "cover_letter_docs": cover_rows,
            "alembic_match": restore_rev == rev,
            "table_count_match": restore_tables == table_count,
            "passed": restore_rev == rev and restore_tables == table_count and orphan_tasks == 0,
        }
    )
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    (EVIDENCE / "backup_restore_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (EVIDENCE / "backup_restore_cert.txt").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
