"""Health check for the existing Celery worker. It does not enqueue a task."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from backend.docker.staging_secrets import SecretRejected, load_application_env

PING_TIMEOUT_SECONDS = 5


def ping_command() -> list[str]:
    return [
        "celery",
        "-A",
        "backend.app.worker",
        "inspect",
        "ping",
        "--timeout",
        str(PING_TIMEOUT_SECONDS),
    ]


def celery_process_present() -> bool:
    proc = Path("/proc")
    if not proc.is_dir():
        return False
    own_pid = str(os.getpid())
    for entry in proc.iterdir():
        if not entry.name.isdigit() or entry.name == own_pid:
            continue
        try:
            command = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "ignore")
        except OSError:
            continue
        if "celery" in command and "backend.app.worker" in command:
            return True
    return False


def evaluate(*, process_present: bool, ping_code: int | None) -> int:
    if not process_present:
        print("worker process absent", file=sys.stderr)
        return 1
    if ping_code != 0:
        print("broker or worker ping failed", file=sys.stderr)
        return 2
    return 0


def run_check(process_present, ping) -> int:
    if not process_present():
        return evaluate(process_present=False, ping_code=None)
    try:
        code = ping()
    except subprocess.TimeoutExpired:
        print("worker health check timed out", file=sys.stderr)
        return 2
    return evaluate(process_present=True, ping_code=code)


def ping_broker() -> int:
    secret_dir = Path(os.environ.get("STAGING_SECRET_DIR", "/run/secrets"))
    try:
        loaded = load_application_env(secret_dir)
    except SecretRejected as exc:
        print(exc, file=sys.stderr)
        return 2
    env = os.environ.copy()
    env["REDIS_URL"] = loaded["REDIS_URL"]
    completed = subprocess.run(
        ping_command(),
        env=env,
        capture_output=True,
        text=True,
        timeout=PING_TIMEOUT_SECONDS + 3,
        check=False,
    )
    return completed.returncode


def main() -> int:
    return run_check(celery_process_present, ping_broker)


if __name__ == "__main__":
    sys.exit(main())
