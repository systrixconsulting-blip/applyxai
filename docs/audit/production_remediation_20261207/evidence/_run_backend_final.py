"""Run full backend suite with disposable TEST_POSTGRES_URL from .env.dev (no secret echo)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[4]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from dotenv import dotenv_values

# Only pull disposable DB password — do not dump .env.dev Celery/Redis names into pytest.
dev = {k: v for k, v in dotenv_values(ROOT / ".env.dev").items() if v}
env = dict(os.environ)
env["PYTHONPATH"] = str(ROOT)
env["APP_ENV"] = "test"
# Keep suite defaults for Celery queue naming assertions.
env.pop("CELERY_QUEUE_NAME", None)
password = dev.get("APPLYXAINEW_TEST_DB_PASSWORD") or ""
env["TEST_POSTGRES_URL"] = (
    f"postgresql+psycopg://applyxainew_test:{quote(password, safe='')}@127.0.0.1:5435/applyxainew_test"
)

junit = ROOT / "docs/audit/production_remediation_20261207/evidence/r2_backend_full_green_junit.xml"
log = ROOT / "docs/audit/production_remediation_20261207/evidence/r2_backend_full_green_pytest.txt"

cmd = [
    sys.executable,
    "-m",
    "pytest",
    "backend/tests",
    "-q",
    "--tb=line",
    f"--junitxml={junit}",
]
with log.open("w", encoding="utf-8", errors="replace") as fh:
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=fh, stderr=subprocess.STDOUT, check=False)
print(f"exit={proc.returncode} junit={junit.name} log={log.name}")
raise SystemExit(proc.returncode)
