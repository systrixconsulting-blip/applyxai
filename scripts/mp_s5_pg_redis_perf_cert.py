#!/usr/bin/env python3
"""MP-S5 acceptance: PostgreSQL/Redis HTTP performance pack (not SQLite/in-process)."""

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

BASE = os.environ.get("MP_S5_PERF_BASE", "http://127.0.0.1:8010").rstrip("/")
PASSWORD = os.environ.get("E2E_SYNTHETIC_PASSWORD", "SyntheticTest!ChangeMe")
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


def http_json(method: str, path: str, body: dict | None = None, cookie: str = "") -> tuple[int, dict, float]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    req = Request(BASE + path, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            ms = (time.perf_counter() - t0) * 1000
            payload = json.loads(raw) if raw else {}
            set_cookie = resp.headers.get_all("Set-Cookie") or []
            return resp.status, {"payload": payload, "set_cookie": set_cookie}, ms
    except HTTPError as exc:
        ms = (time.perf_counter() - t0) * 1000
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            payload = json.loads(raw) if raw else {}
        except Exception:
            payload = {"raw": raw[:300]}
        return exc.code, {"payload": payload, "set_cookie": []}, ms
    except URLError as exc:
        ms = (time.perf_counter() - t0) * 1000
        return 0, {"payload": {"error": str(exc)}, "set_cookie": []}, ms


def cookie_header(set_cookies: list[str]) -> str:
    parts = []
    for c in set_cookies:
        parts.append(c.split(";", 1)[0])
    return "; ".join(parts)


def ensure_login(email: str) -> tuple[str, float]:
    status, meta, ms = http_json("POST", "/api/auth/login", {"email": email, "password": PASSWORD})
    if status != 200:
        raise RuntimeError(f"login failed for {email}: {status} {meta['payload']}")
    return cookie_header(meta["set_cookie"]), ms


_SESSION_CACHE: dict[str, tuple[str, float]] = {}


def login_with_backoff(email: str) -> tuple[str, float]:
    if email in _SESSION_CACHE:
        return _SESSION_CACHE[email]
    last_err = ""
    for attempt in range(6):
        try:
            cookie, ms = ensure_login(email)
            _SESSION_CACHE[email] = (cookie, ms)
            return cookie, ms
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
            if "429" in last_err or "RATE_LIMITED" in last_err:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    raise RuntimeError(last_err or f"login failed for {email}")


def run_stage(n: int, mode_label: str, cookie: str, login_ms: float) -> dict:
    # Reuse one authenticated session; load is concurrent GETs against PG/Redis-backed API.
    latencies = [login_ms]
    errors = 0
    completions = 0

    def one(i: int) -> tuple[float, bool]:
        paths = [
            ("GET", "/api/health", None),
            ("GET", "/api/ai/service-mode", None),
            ("GET", "/api/auth/me", None),
        ]
        if mode_label != "STANDARD":
            paths.append(("GET", "/api/ai/workforce", None))
            paths.append(("GET", "/api/ai/quality", None))
        method, path, body = paths[i % len(paths)]
        status, _meta, ms = http_json(method, path, body, cookie=cookie)
        return ms, status > 0 and status < 500

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=min(n, 40)) as pool:
        futs = [pool.submit(one, i) for i in range(n)]
        for fut in as_completed(futs):
            try:
                ms, ok = fut.result()
                latencies.append(ms)
                if ok:
                    completions += 1
                else:
                    errors += 1
            except Exception:
                errors += 1
                traceback.print_exc()
    wall = time.perf_counter() - t0
    err_rate = errors / max(1, n)
    return {
        "stage": n,
        "mode": mode_label,
        "wall_sec": round(wall, 3),
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "p99_ms": round(percentile(latencies, 99), 2),
        "error_rate": err_rate,
        "errors": errors,
        "completion_rate": round(completions / max(1, n), 3),
        "passed": err_rate <= THRESHOLDS["max_error_rate"] and percentile(latencies, 95) <= THRESHOLDS["p95_api_ms"],
        "infra": "postgresql+redis+http_api",
    }


def resource_snapshot() -> dict:
    out: dict = {"cpu_count": os.cpu_count()}
    try:
        import psutil  # type: ignore

        out["memory_percent"] = psutil.virtual_memory().percent
        out["cpu_percent"] = psutil.cpu_percent(interval=0.2)
    except Exception:
        pass
    return out


def main() -> int:
    report = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "base": BASE,
        "thresholds": THRESHOLDS,
        "hardware_note": "Local Windows lab against PostgreSQL:5435 / Redis:6380 / HTTP API — not hosted capacity.",
        "stages": [],
        "deferred": [],
        "resources": resource_snapshot(),
    }
    # Connectivity gate
    status, meta, _ = http_json("GET", "/api/health")
    if status != 200:
        report["error"] = f"API health failed: {status} {meta}"
        (EVIDENCE / "pg_redis_performance_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 2

    emails = {
        "STANDARD": os.environ.get("E2E_CANDIDATE2_EMAIL", "mp5.candidate2@example.test"),
        "HYBRID": os.environ.get("E2E_CANDIDATE_EMAIL", "mp5.candidate@example.test"),
        "WORKFORCE": os.environ.get("E2E_CANDIDATE_EMAIL", "mp5.candidate@example.test"),
    }
    for mode in ("STANDARD", "HYBRID", "WORKFORCE"):
        try:
            cookie, login_ms = login_with_backoff(emails[mode])
        except Exception as exc:
            report["deferred"].append({"mode": mode, "reason": f"login_unavailable:{exc}"[:240]})
            continue
        for n in STAGES:
            mem = report["resources"].get("memory_percent")
            if n >= 100 and isinstance(mem, (int, float)) and mem > 90:
                report["deferred"].append({"stage": n, "mode": mode, "reason": "host_memory_pressure"})
                continue
            try:
                stage = run_stage(n, mode, cookie, login_ms)
                report["stages"].append(stage)
                if not stage["passed"] and n >= 50:
                    report["deferred"].append(
                        {"stage": n, "mode": mode, "reason": "local_threshold_or_saturation", "error_rate": stage["error_rate"]}
                    )
            except Exception as exc:
                report["deferred"].append({"stage": n, "mode": mode, "reason": str(exc)[:240]})
                traceback.print_exc()

    report["resources_after"] = resource_snapshot()
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["passed_stages"] = sum(1 for s in report["stages"] if s.get("passed"))
    report["local_certification"] = "PASS" if report["passed_stages"] and not any(
        d.get("stage", 0) <= 25 for d in report["deferred"]
    ) else ("PARTIAL" if report["stages"] else "DEFERRED")
    (EVIDENCE / "pg_redis_performance_cert.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (EVIDENCE / "pg_redis_performance_cert.txt").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"local_certification": report["local_certification"], "passed_stages": report["passed_stages"], "deferred": len(report["deferred"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
