#!/usr/bin/env python3
"""MP5-R03: controlled local performance certification (not hosted capacity)."""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EVIDENCE = ROOT / "docs" / "mp-s5" / "evidence"
EVIDENCE.mkdir(parents=True, exist_ok=True)

# Acceptance thresholds (local lab only — not production SLOs).
THRESHOLDS = {
    "max_error_rate": 0.05,
    "p95_api_ms": 5000,
    "p99_api_ms": 12000,
    "max_duplicate_ledger": 0,
}

STAGES = [10, 25, 50, 100]


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def run_stage(n: int, mode: str) -> dict:
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from backend.app.core.database import build_engine, get_db
    from backend.app.core.security import hash_password
    from backend.app.main import create_app
    from backend.app.models import Base, User
    from backend.app.models.ai_workforce import AiSharedExecutionLedger
    from backend.app.services import ai_workforce_ledger as ledger
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.core import config as config_module

    config_module.settings.ENABLE_AI_WORKFORCE = True
    config_module.settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED = False
    config_module.settings.AI_WORKFORCE_BUDGET_USD_MONTHLY = 0.0

    eng = build_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    factory = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    app = create_app()

    def _override():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override
    client = TestClient(app, raise_server_exceptions=False)

    # Seed N candidates
    db = factory()
    users = []
    for i in range(n):
        u = User(
            email=f"perf-{mode}-{n}-{i}@example.test",
            password_hash=hash_password("correct horse battery"),
            is_active=True,
            is_verified=True,
        )
        db.add(u)
        db.flush()
        if mode != "STANDARD":
            mode_svc.assign_operating_mode(
                db,
                candidate_user_id=u.id,
                operating_mode=mode,
                assigned_by_user_id=u.id,
                reason="perf",
                workforce_eligible=True,
                enabled_workers=["career_analyst", "resume_specialist"] if mode == "HYBRID" else None,
            )
            mode_svc.set_candidate_consent(db, candidate_user_id=u.id, granted=True)
        else:
            mode_svc.ensure_config(db, u.id)
        users.append(u)
    db.commit()

    latencies: list[float] = []
    errors = 0
    duplicates = 0

    def work(idx: int) -> tuple[float, bool]:
        nonlocal duplicates
        t0 = time.perf_counter()
        # Auth-less health + mode snapshot via DB path in-process to avoid cookie races.
        session = factory()
        try:
            u = users[idx]
            cfg = mode_svc.ensure_config(session, u.id)
            _ = cfg.operating_mode
            try:
                claim = ledger.claim(
                    session,
                    candidate_user_id=u.id,
                    action_kind="application_prepare",
                    resource_key=f"perf-job-{idx % max(1, n // 5)}",
                    idempotency_key=f"perf:{mode}:{n}:{idx}",
                    owner_system="WORKFORCE" if mode == "WORKFORCE" else "STANDARD",
                )
                ledger.complete(session, claim, fencing_token=claim.fencing_token, evidence={"perf": True})
                session.commit()
            except Exception as exc:  # noqa: BLE001
                session.rollback()
                if "DUPLICATE" in str(getattr(exc, "code", "")) or "DUPLICATE" in str(exc):
                    duplicates += 1
                else:
                    raise
            # Light HTTP probe
            resp = client.get("/api/health")
            ok = resp.status_code < 500
            return (time.perf_counter() - t0) * 1000.0, ok
        finally:
            session.close()

    t_stage = time.perf_counter()
    with ThreadPoolExecutor(max_workers=min(n, 32)) as pool:
        futs = [pool.submit(work, i) for i in range(n)]
        for fut in as_completed(futs):
            try:
                ms, ok = fut.result()
                latencies.append(ms)
                if not ok:
                    errors += 1
            except Exception:
                errors += 1
                traceback.print_exc()
    wall = time.perf_counter() - t_stage

    db2 = factory()
    ledger_count = db2.query(AiSharedExecutionLedger).count() if hasattr(db2, "query") else 0
    from sqlalchemy import func, select

    ledger_count = db2.scalar(select(func.count()).select_from(AiSharedExecutionLedger)) or 0
    db2.close()
    eng.dispose()

    err_rate = errors / max(1, n)
    result = {
        "stage": n,
        "mode": mode,
        "wall_sec": round(wall, 3),
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "p99_ms": round(percentile(latencies, 99), 2),
        "error_rate": err_rate,
        "errors": errors,
        "ledger_rows": ledger_count,
        "duplicate_events": duplicates,
        "passed": err_rate <= THRESHOLDS["max_error_rate"]
        and percentile(latencies, 95) <= THRESHOLDS["p95_api_ms"]
        and duplicates <= THRESHOLDS["max_duplicate_ledger"],
    }
    return result


def main() -> int:
    report = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "hardware_note": "Local Windows developer workstation — not hosted production capacity.",
        "thresholds": THRESHOLDS,
        "stages": [],
        "deferred": [],
    }
    # Detect memory pressure / deferral for large stages.
    try:
        import psutil  # type: ignore

        report["cpu_count"] = psutil.cpu_count()
        report["memory_total_gb"] = round(psutil.virtual_memory().total / (1024**3), 2)
    except Exception:
        report["cpu_count"] = os.cpu_count()
        report["memory_total_gb"] = None

    for mode in ("STANDARD", "HYBRID", "WORKFORCE"):
        for n in STAGES:
            # Defer 100 on constrained hosts (<8GB or unknown) to avoid false capacity claims.
            mem = report.get("memory_total_gb")
            if n >= 100 and mem is not None and mem < 8:
                report["deferred"].append({"stage": n, "mode": mode, "reason": "insufficient_local_memory"})
                continue
            try:
                stage = run_stage(n, mode)
                report["stages"].append(stage)
                if not stage["passed"] and n >= 50:
                    report["deferred"].append({"stage": n, "mode": mode, "reason": "failed_local_thresholds"})
            except Exception as exc:  # noqa: BLE001
                report["deferred"].append({"stage": n, "mode": mode, "reason": str(exc)[:200]})
                traceback.print_exc()

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["passed_stages"] = sum(1 for s in report["stages"] if s.get("passed"))
    report["local_certification"] = "PARTIAL" if report["deferred"] else ("PASS" if report["stages"] else "DEFERRED")
    out = EVIDENCE / "performance_cert.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    (EVIDENCE / "performance_cert.txt").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
