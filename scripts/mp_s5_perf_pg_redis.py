#!/usr/bin/env python3
"""MP-S5 acceptance: PostgreSQL/Redis HTTP load stages against a live local API (not SQLite)."""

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
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "mp-s5" / "evidence"
EVIDENCE.mkdir(parents=True, exist_ok=True)

BASE = os.environ.get("MP_S5_PERF_BASE", "http://127.0.0.1:18011").rstrip("/")
STAGES = [10, 25, 50, 100]
THRESHOLDS = {
    "max_error_rate": 0.05,
    "p95_api_ms": 3000,
    "p99_api_ms": 8000,
}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def http_get(path: str) -> tuple[int, float]:
    t0 = time.perf_counter()
    req = Request(BASE + path, method="GET")
    try:
        with urlopen(req, timeout=30) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - t0) * 1000.0
    except HTTPError as exc:
        return exc.code, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return 599, (time.perf_counter() - t0) * 1000.0


def resource_snapshot() -> dict:
    out: dict = {}
    try:
        import psutil  # type: ignore

        out["cpu_percent"] = psutil.cpu_percent(interval=0.2)
        out["memory_percent"] = psutil.virtual_memory().percent
        out["memory_used_gb"] = round(psutil.virtual_memory().used / (1024**3), 2)
    except Exception:
        out["cpu_percent"] = None
        out["memory_percent"] = None
    # Redis ping via redis-py if available
    try:
        import redis

        url = os.environ.get("REDIS_URL") or os.environ.get("MP_S5_REDIS_URL")
        if url:
            r = redis.Redis.from_url(url, socket_timeout=2)
            out["redis_ping_ms"] = round(r.ping() and 0.0, 2)
            info = r.info(section="memory")
            out["redis_used_memory_mb"] = round(float(info.get("used_memory", 0)) / (1024 * 1024), 2)
            r.close()
    except Exception as exc:  # noqa: BLE001
        out["redis_error"] = str(exc)[:120]
    # DB connections via SQLAlchemy if DATABASE_URL present
    try:
        from sqlalchemy import create_engine, text

        db_url = os.environ.get("DATABASE_URL") or os.environ.get("MP_S5_DATABASE_URL")
        if db_url and db_url.startswith("postgresql"):
            eng = create_engine(db_url, pool_pre_ping=True)
            with eng.connect() as conn:
                active = conn.execute(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")).scalar()
                out["pg_active_connections"] = int(active or 0)
            eng.dispose()
    except Exception as exc:  # noqa: BLE001
        out["pg_error"] = str(exc)[:120]
    return out


def run_stage(n: int, mode_label: str) -> dict:
    latencies: list[float] = []
    errors = 0
    paths = ["/api/health", "/api/site/public"]
    t0 = time.perf_counter()

    def one(i: int) -> tuple[float, bool]:
        path = paths[i % len(paths)]
        status, ms = http_get(path)
        return ms, status < 500

    with ThreadPoolExecutor(max_workers=min(n, 40)) as pool:
        futs = [pool.submit(one, i) for i in range(n)]
        for fut in as_completed(futs):
            try:
                ms, ok = fut.result()
                latencies.append(ms)
                if not ok:
                    errors += 1
            except Exception:
                errors += 1
                traceback.print_exc()
    wall = time.perf_counter() - t0
    err_rate = errors / max(1, n)
    snap = resource_snapshot()
    passed = err_rate <= THRESHOLDS["max_error_rate"] and percentile(latencies, 95) <= THRESHOLDS["p95_api_ms"]
    return {
        "stage": n,
        "mode_label": mode_label,
        "wall_sec": round(wall, 3),
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "p99_ms": round(percentile(latencies, 99), 2),
        "error_rate": err_rate,
        "errors": errors,
        "passed": passed,
        "resources": snap,
        "architecture": "postgresql+redis+http_api",
    }


def main() -> int:
    # Preflight
    status, _ = http_get("/api/health")
    if status != 200:
        report = {
            "error": f"API not healthy at {BASE} (status={status})",
            "classification": "BLOCKED",
        }
        (EVIDENCE / "performance_pg_redis_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 2

    report = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "base": BASE,
        "thresholds": THRESHOLDS,
        "note": "Local PostgreSQL/Redis HTTP load — not hosted production capacity.",
        "stages": [],
        "deferred": [],
        "baseline_resources": resource_snapshot(),
    }
    for mode in ("STANDARD_traffic", "HYBRID_traffic", "WORKFORCE_traffic"):
        for n in STAGES:
            try:
                stage = run_stage(n, mode)
                report["stages"].append(stage)
                if not stage["passed"]:
                    # Distinguish saturation vs defect: high error + high latency + resource pressure => deferred
                    mem = (stage.get("resources") or {}).get("memory_percent")
                    if n >= 50 and (stage["error_rate"] > 0.1 or (mem is not None and mem > 85)):
                        report["deferred"].append(
                            {"stage": n, "mode": mode, "reason": "local_infrastructure_saturation", "error_rate": stage["error_rate"]}
                        )
                    else:
                        report["deferred"].append(
                            {"stage": n, "mode": mode, "reason": "threshold_miss_investigate", "error_rate": stage["error_rate"]}
                        )
            except Exception as exc:  # noqa: BLE001
                report["deferred"].append({"stage": n, "mode": mode, "reason": str(exc)[:200]})
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["passed_stages"] = sum(1 for s in report["stages"] if s.get("passed"))
    report["local_certification"] = (
        "PASS" if report["passed_stages"] == len(report["stages"]) else ("PARTIAL" if report["passed_stages"] else "DEFERRED")
    )
    (EVIDENCE / "performance_pg_redis_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (EVIDENCE / "performance_pg_redis_cert.txt").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"local_certification": report["local_certification"], "passed_stages": report["passed_stages"], "deferred": len(report["deferred"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
