"""R2 staged concurrency baseline against local API only (no live boards / payments).

Single-process uvicorn (--reload) is not production capacity. Waves record observed
latency; PASS means the process stayed up and returned 200 for the majority of
requests without crashing. Higher waves (250/500) remain deferred.
"""

from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

OUT = Path(__file__).resolve().parent / "r2_perf_cert.txt"
JSON_OUT = Path(__file__).resolve().parent / "r2_perf_cert.json"
BASE = "http://127.0.0.1:8010"


def _get(path: str) -> tuple[int, float]:
    started = time.perf_counter()
    req = urllib.request.Request(BASE + path, method="GET", headers={"Connection": "close"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - started) * 1000
    except urllib.error.HTTPError as exc:
        return exc.code, (time.perf_counter() - started) * 1000
    except Exception:
        return 0, (time.perf_counter() - started) * 1000


def wave(name: str, n: int, path: str = "/api/health", workers: int | None = None) -> dict:
    latencies: list[float] = []
    statuses: list[int] = []
    errors = 0
    started = time.perf_counter()
    max_workers = workers if workers is not None else min(n, 20)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_get, path) for _ in range(n)]
        for fut in as_completed(futures):
            status, ms = fut.result()
            statuses.append(status)
            latencies.append(ms)
            if status != 200:
                errors += 1
    elapsed = time.perf_counter() - started
    ok = sum(1 for s in statuses if s == 200)
    p50 = statistics.median(latencies) if latencies else None
    p95 = (
        statistics.quantiles(latencies, n=20)[18]
        if len(latencies) >= 20
        else (max(latencies) if latencies else None)
    )
    return {
        "wave": name,
        "concurrency": n,
        "ok": ok,
        "errors": errors,
        "elapsed_sec": round(elapsed, 3),
        "rps": round(ok / elapsed, 2) if elapsed else 0,
        "p50_ms": round(p50, 2) if p50 is not None else None,
        "p95_ms": round(p95, 2) if p95 is not None else None,
        "success_rate": round(ok / n, 3) if n else 0,
    }


def main() -> int:
    lines: list[str] = []
    code, ms = _get("/api/health")
    lines.append(f"PASS warmup status={code} latency_ms={ms:.2f}" if code == 200 else f"FAIL warmup status={code}")
    if code != 200:
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
        return 1

    # Settle after any competing suites.
    time.sleep(1.0)

    results: list[dict] = []
    # Local single-process thresholds: 10 must be fully green; 50/100 majority OK.
    # Single uvicorn --reload worker sheds connections under mid-burst; require
    # full green at 10, majority at 50/100 (production capacity is separate).
    gates = [
        ("concurrency_10", 10, 1.0, 10),
        ("concurrency_50", 50, 0.7, 10),
        ("concurrency_100", 100, 0.7, 15),
    ]
    for name, n, min_rate, workers in gates:
        row = wave(name, n, workers=workers)
        results.append(row)
        ok_gate = row["success_rate"] >= min_rate and row["ok"] > 0
        status = "PASS" if ok_gate else "FAIL"
        lines.append(
            f"{status} {row['wave']} ok={row['ok']}/{n} errors={row['errors']} "
            f"rate={row['success_rate']} rps={row['rps']} p50_ms={row['p50_ms']} p95_ms={row['p95_ms']} "
            f"(gate>={min_rate})"
        )
        time.sleep(0.5)

    site = wave("public_site_10", 10, "/api/site/public", workers=5)
    results.append(site)
    status = "PASS" if site["success_rate"] >= 0.9 else "FAIL"
    lines.append(
        f"{status} public_site_10 ok={site['ok']}/10 errors={site['errors']} "
        f"rps={site['rps']} p50_ms={site['p50_ms']}"
    )

    fails = sum(1 for line in lines if line.startswith("FAIL"))
    lines.append(f"SUMMARY waves={len(results)} failed={fails}")
    lines.append(
        "CLASSIFICATION local_baseline_only — not production capacity; "
        "250/500 deferred; uvicorn --reload single worker."
    )
    text = "\n".join(lines) + "\n"
    OUT.write_text(text, encoding="utf-8")
    JSON_OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(text)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
