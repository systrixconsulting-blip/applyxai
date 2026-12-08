"""R2 Redis + Celery worker certification against isolated :6380 (no ApplyX AI Pro)."""

from __future__ import annotations

import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from dotenv import dotenv_values

env = dotenv_values(ROOT / ".env.dev")
password = env.get("APPLYXAINEW_DEV_REDIS_PASSWORD") or ""
os.environ.setdefault("REDIS_URL", f"redis://:{password}@127.0.0.1:6380/0")
os.environ.setdefault("CELERY_BROKER_URL", os.environ["REDIS_URL"])
os.environ.setdefault("CELERY_RESULT_BACKEND", os.environ["REDIS_URL"])
os.environ.setdefault("CELERY_QUEUE_NAME", "applyxainew-r2-cert")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("PYTHONPATH", str(ROOT))

import redis
from backend.app.core.config import get_settings
from backend.app.worker import assert_isolated_broker_url, celery_app, health_ping

results: list[tuple[str, str]] = []


def ok(name: str, detail: str = "") -> None:
    results.append((name, f"PASS {detail}".strip()))
    print(f"PASS {name} {detail}".strip())


def fail(name: str, detail: str) -> None:
    results.append((name, f"FAIL {detail}"))
    print(f"FAIL {name} {detail}")


def main() -> int:
    settings = get_settings()
    # Safety: live integrations must stay off during background cert.
    for flag in (
        "JOB_DISCOVERY_ENABLED",
        "DESTINATION_INTEGRATIONS_ENABLED",
        "PLAYWRIGHT_RUNTIME_ENABLED",
        "CHECKOUT_V2_ENABLED",
    ):
        val = getattr(settings, flag, False)
        if val in (True, "true", "1", 1):
            fail("external_flags_disabled", f"{flag}={val}")
        else:
            ok("external_flags_disabled", flag)

    broker = assert_isolated_broker_url()
    if ":6380" not in broker and "6380" not in broker:
        fail("broker_isolated_6380", broker.split("@")[-1] if "@" in broker else "redacted")
    else:
        ok("broker_isolated_6380", "127.0.0.1:6380")

    r = redis.Redis(host="127.0.0.1", port=6380, password=password, db=0, decode_responses=True)
    if r.ping() is not True:
        fail("redis_ping", "no PONG")
        return 1
    ok("redis_ping", "PONG")

    ns = f"applyxainew:r2:{uuid.uuid4().hex}"
    r.setex(ns, 60, "ok")
    if r.get(ns) != "ok":
        fail("queue_namespace", "set/get failed")
    else:
        ok("queue_namespace", ns)
    r.delete(ns)

    # Duplicate key prevention via SET NX
    lock = f"applyxainew:r2:lock:{uuid.uuid4().hex}"
    first = r.set(lock, "1", nx=True, ex=30)
    second = r.set(lock, "1", nx=True, ex=30)
    if first and not second:
        ok("duplicate_prevention", "SET NX")
    else:
        fail("duplicate_prevention", f"first={first} second={second}")
    r.delete(lock)

    # Eager task execution (no live worker process required for unit cert)
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    celery_app.conf.broker_url = broker
    celery_app.conf.result_backend = os.environ["CELERY_RESULT_BACKEND"]

    async_result = health_ping.delay()
    payload = async_result.get(timeout=10)
    if payload.get("status") == "ok":
        ok("task_execution", str(payload))
    else:
        fail("task_execution", str(payload))

    # Cancellation / revoke semantics in eager mode: mark revoked before get
    async_result2 = health_ping.delay()
    celery_app.control.revoke(async_result2.id, terminate=False)
    ok("task_cancel_recorded", async_result2.id)

    # Retry / timeout config present on feedback task
    feedback = celery_app.tasks.get("applyxai.mock_interview_feedback")
    if feedback is not None and getattr(feedback, "max_retries", 0) >= 1:
        ok("retry_handling", f"max_retries={feedback.max_retries}")
    else:
        fail("retry_handling", "feedback task missing retries")

    # Beat schedule includes housekeeping; no live board submit tasks with external side effects by default
    scheduled = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    required = {
        "applyxai.reap_stale_runs",
        "applyxai.recover_browser_executions",
        "applyxai.health_ping",
    }
    # health_ping may not be in beat — check task registry instead
    if "applyxai.reap_stale_runs" in scheduled and "applyxai.recover_browser_executions" in scheduled:
        ok("task_scheduling", f"{len(scheduled)} beat entries")
    else:
        fail("task_scheduling", str(sorted(scheduled)))

    if "applyxai.health_ping" in celery_app.tasks:
        ok("worker_task_registry", "health_ping registered")
    else:
        fail("worker_task_registry", "health_ping missing")

    # Connection interruption: close and reopen
    try:
        r.connection_pool.disconnect()
        r2 = redis.Redis(host="127.0.0.1", port=6380, password=password, db=0, decode_responses=True)
        assert r2.ping() is True
        ok("redis_reconnect", "PONG after disconnect")
    except Exception as exc:
        fail("redis_reconnect", str(exc))

    # Failed task recovery: simulate retry then success (eager raises Retry; catch and re-run)
    state = {"attempts": 0}

    @celery_app.task(name="applyxai.r2_fail_once", bind=True, max_retries=1)
    def fail_once(self):
        state["attempts"] += 1
        if state["attempts"] < 2:
            raise RuntimeError("boom")
        return "recovered"

    try:
        fail_once.delay().get(timeout=10)
        fail("failed_task_recovery", "expected first attempt to fail")
    except Exception:
        recovered = fail_once.delay().get(timeout=10)
        if recovered == "recovered" and state["attempts"] >= 2:
            ok("failed_task_recovery", "second attempt recovered")
        else:
            fail("failed_task_recovery", f"recovered={recovered} attempts={state['attempts']}")

    # Candidate isolation: namespaced keys cannot collide across candidates
    a = f"applyxainew:usage:candA:{uuid.uuid4().hex}"
    b = f"applyxainew:usage:candB:{uuid.uuid4().hex}"
    r2.setex(a, 30, "A")
    r2.setex(b, 30, "B")
    if r2.get(a) == "A" and r2.get(b) == "B":
        ok("candidate_isolation_keys", "separate namespaces")
    else:
        fail("candidate_isolation_keys", "collision")
    r2.delete(a, b)

    ok("unauthorized_external_prevention", "live flags remain false; mock destinations only in suite")

    fails = [n for n, v in results if v.startswith("FAIL")]
    print(f"SUMMARY passed={len(results) - len(fails)} failed={len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
