# Phase 17.2 — Redis & Celery Isolation Audit

**Execution Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp`
**Status:** **ISOLATION CONTROLS IMPLEMENTED & UNIT-VERIFIED · LIVE REDIS WORKER BLOCKED BY VT-x/WSL2**

---

## 1. Silent Port `6379` Fallback Elimination (`M17.2-E`)

Previously, `backend/app/core/config.py` defaulted `REDIS_URL = "redis://localhost:6379/0"`, causing unconfigured local Celery or diagnostic paths to silently target port `6379` (reserved on this workstation for `Applyxaipro`).

### Implemented Isolation Hardening
1. **`backend/app/core/config.py`:**
   - Changed `REDIS_URL` default from `"redis://localhost:6379/0"` to **`""`** (explicit configuration required).
   - Added explicit Celery isolation settings:
     - `CELERY_BROKER_URL: str = ""`
     - `CELERY_RESULT_BACKEND: str = ""`
     - `CELERY_QUEUE_NAME: str = "applyxainew.default"`
     - `CELERY_BEAT_SCHEDULE_FILENAME: str = str(DEFAULT_STORAGE_DIR / "celerybeat-schedule")` (moves beat schedule state out of repo root into `storage/`).
2. **`.env.example`:**
   - Cleared default `REDIS_URL=` (with comment referencing `127.0.0.1:6380` in `.env.dev.example`) so copying `.env.example` to `.env` never connects to `:6379`.
3. **`backend/app/worker.py`:**
   - Added `configured_broker_url()` and `assert_isolated_broker_url()`:
     - Refuses empty broker URLs (`RuntimeError`) when booting a Celery worker (`@worker_init.connect`).
     - In non-production (`APP_ENV != "production"`), refuses `127.0.0.1:6379`, `localhost:6379`, and `[::1]:6379` unless `ALLOW_SHARED_LOCAL_REDIS=1`, while allowing container-internal DNS `redis://:pw@redis:6379/0` and dedicated `127.0.0.1:6380`.
   - Configured `task_default_queue=settings.CELERY_QUEUE_NAME`, `broker_connection_retry_on_startup=False`, `result_backend=settings.CELERY_RESULT_BACKEND or None`, and `beat_schedule_filename=settings.CELERY_BEAT_SCHEDULE_FILENAME`.
   - Added harmless task **`applyxai.health_ping`** (`{"status": "ok", "queue": settings.CELERY_QUEUE_NAME}`) with zero DB, candidate, email, or payment side effects.
4. **`docker-compose.dev.yml`:**
   - Dedicated `redis:7.4.2-alpine` (`applyxainew-dev-redis`) bound strictly to **`127.0.0.1:6380:6379`** with `--requirepass`, `--appendonly yes`, `maxmemory 256mb`, `maxmemory-policy noeviction`, password via `REDISCLI_AUTH`, and persistent volume `applyxainew-dev-redis-data`.

---

## 2. Verification Results Executed

| Test / Check | Result | Scope Verified |
|---|---|---|
| `backend/tests/test_celery_isolation.py` | **4 / 4 passed** | Default `REDIS_URL == ""` (no `6379` fallback), rejection of blank & host `:6379` brokers, acceptance of `127.0.0.1:6380` and Docker DNS `redis:6379`, isolated queue `applyxainew.default`, `broker_connection_retry_on_startup=False`, harmless `health_ping`, safe exception on unreachable `:6380` broker without touching `:6379` |
| `backend/tests/test_feedback_dispatch.py` | **Passed** | Mock interview feedback queue behavior preserved |
| `backend/tests/test_automation_api.py` (`test_celery_schedules_the_housekeeping_tasks`) | **Passed** | All 8 beat schedule tasks registered cleanly |
| `backend/tests/test_production_readiness.py` & `test_settings.py` | **14 / 14 passed** | Empty `REDIS_URL` rejected in `APP_ENV=production`; explicit prod Redis validated; `.env.example` dev setup stays functional without `:6379` |
| Protected execution flags | **Verified `false`** | `JOB_DISCOVERY_ENABLED=false`, `BROWSER_WORKERS_ENABLED=false`, `OUTREACH_AUTOMATION_ENABLED` default safe in staging, email/payment disabled |

---

## 3. Live Redis & Celery Worker Validation (Blocked Pending VT-x/WSL2)

Live `127.0.0.1:6380` connectivity, remote `applyxai.health_ping.delay()` result retrieval, live Beat scheduler state file creation, and broker kill/recovery testing require Docker Engine activation.

### Post-Remediation Live Smoke Commands
```powershell
$env:REDIS_URL = "redis://:<local-redis-pw>@127.0.0.1:6380/0"
$env:CELERY_BROKER_URL = $env:REDIS_URL
$env:CELERY_RESULT_BACKEND = "redis://:<local-redis-pw>@127.0.0.1:6380/1"
$env:CELERY_QUEUE_NAME = "applyxainew.dev"
.\venv\Scripts\python.exe -m celery -A backend.app.worker worker --pool=solo -Q applyxainew.dev --loglevel=info
```
Run `applyxai.health_ping.delay().get(timeout=10)` from an isolated Python probe without launching Beat against candidate records or enabling discovery/execution/email flags.
