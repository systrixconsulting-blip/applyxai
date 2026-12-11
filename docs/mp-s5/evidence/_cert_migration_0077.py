"""Disposable certification: 0076 <-> 0077 on applyxainew_test. No stamp. No candidate wipe."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ALEMBIC = [str(ROOT / "venv" / "Scripts" / "python.exe"), "-m", "alembic", "-c", "backend/alembic.ini"]


def run(args: list[str]) -> str:
    env = os.environ.copy()
    proc = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    print(out)
    if proc.returncode != 0:
        raise SystemExit(f"command failed: {' '.join(args)}")
    return out


def current() -> str:
    out = run(ALEMBIC + ["current"])
    for line in out.splitlines():
        line = line.strip()
        if line and line[0].isdigit():
            return line.split()[0]
    return out


def main() -> None:
    if "TEST_POSTGRES_URL" not in os.environ and "DATABASE_URL" not in os.environ:
        raise SystemExit("Set DATABASE_URL or TEST_POSTGRES_URL")
    if "DATABASE_URL" not in os.environ and "TEST_POSTGRES_URL" in os.environ:
        os.environ["DATABASE_URL"] = os.environ["TEST_POSTGRES_URL"]

    print("START current=", current())
    run(ALEMBIC + ["upgrade", "0077"])
    assert current().startswith("0077"), current()
    print("PASS upgrade 0076->0077")

    run(ALEMBIC + ["downgrade", "0076"])
    assert current().startswith("0076"), current()
    print("PASS downgrade 0077->0076")

    run(ALEMBIC + ["upgrade", "0077"])
    assert current().startswith("0077"), current()
    print("PASS re-upgrade 0076->0077")
    print("CERT_0077_OK")


if __name__ == "__main__":
    main()
