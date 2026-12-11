#!/usr/bin/env python3
"""Deepen backup/restore certification: meaningful synthetic workforce record checks + app boot against restore DB."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EVIDENCE = ROOT / "docs" / "mp-s5" / "evidence"

RESTORE_URL = os.environ.get(
    "MP_S5_RESTORE_DATABASE_URL",
    "",
)


def main() -> int:
    # Load .env.dev-style URL if not provided
    if not RESTORE_URL:
        # Build from env vars without printing secrets
        user = os.environ.get("APPLYXAINEW_TEST_DB_USER", "applyxainew_test")
        pw = os.environ.get("APPLYXAINEW_TEST_DB_PASSWORD", "")
        db = os.environ.get("MP_S5_BACKUP_RESTORE_DB", "applyxainew_restore_cert")
        if not pw:
            print("Missing APPLYXAINEW_TEST_DB_PASSWORD", file=sys.stderr)
            return 2
        url = f"postgresql+psycopg://{user}:{pw}@127.0.0.1:5435/{db}"
    else:
        url = RESTORE_URL
    if "applyxainew_dev" in url:
        raise SystemExit("Refusing restore verification against development database")

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    eng = create_engine(url, pool_pre_ping=True)
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "database": url.split("/")[-1]}
    checks = {}
    with eng.connect() as conn:
        checks["alembic"] = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        for table, key in [
            ("users", "users"),
            ("ai_candidate_service_configs", "service_configs"),
            ("ai_workflows", "workflows"),
            ("ai_tasks", "tasks"),
            ("ai_approvals", "approvals"),
            ("ai_shared_execution_ledger", "ledger"),
            ("resumes", "resumes"),
            ("ai_cover_letter_documents", "cover_letters"),
            ("ai_candidate_feedback", "feedback"),
            ("ai_audit_events", "audit"),
        ]:
            try:
                checks[key] = int(conn.execute(text(f"SELECT count(*) FROM {table}")).scalar() or 0)
            except Exception as exc:  # noqa: BLE001
                checks[key] = f"error:{exc.__class__.__name__}"
        checks["modes"] = [
            dict(row._mapping)
            for row in conn.execute(
                text("SELECT operating_mode, count(*) AS n FROM ai_candidate_service_configs GROUP BY operating_mode")
            )
        ]
        checks["orphan_tasks"] = int(
            conn.execute(
                text(
                    "SELECT count(*) FROM ai_tasks t LEFT JOIN users u ON u.id = t.candidate_user_id WHERE u.id IS NULL"
                )
            ).scalar()
            or 0
        )

    # Application startup against restored DB (create_app + health dependency wiring)
    os.environ["DATABASE_URL"] = url
    os.environ.setdefault("ENABLE_AI_WORKFORCE", "true")
    os.environ.setdefault("AI_WORKFORCE_LIVE_PROVIDER_ENABLED", "false")
    os.environ.setdefault("ALLOW_LIVE_EXTERNAL_ACTIONS", "false")
    from backend.app.core.config import get_settings

    get_settings.cache_clear()
    from backend.app.main import create_app
    from fastapi.testclient import TestClient

    app = create_app()
    client = TestClient(app, raise_server_exceptions=False)
    health = client.get("/api/health")
    checks["app_health_status"] = health.status_code
    checks["app_health_ok"] = health.status_code == 200

    # Safe task recovery probe
    Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    db = Session()
    try:
        from backend.app.services import ai_workforce_engine as engine

        recovered = engine.recover_expired_leases(db)
        checks["recover_expired_leases"] = recovered
        db.rollback()
    except Exception as exc:  # noqa: BLE001
        checks["recover_expired_leases_error"] = str(exc)[:200]
        db.rollback()
    finally:
        db.close()
        eng.dispose()

    meaningful = all(
        isinstance(checks.get(k), int) and checks[k] > 0
        for k in ("users", "service_configs", "workflows", "tasks", "ledger", "cover_letters")
    )
    report["checks"] = checks
    report["meaningful_synthetic_records"] = meaningful
    report["passed"] = (
        checks.get("alembic") == "0079"
        and checks.get("orphan_tasks") == 0
        and checks.get("app_health_ok") is True
        and meaningful
    )
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    (EVIDENCE / "backup_restore_deep_verify.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "meaningful": meaningful, "alembic": checks.get("alembic"), "users": checks.get("users")}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
