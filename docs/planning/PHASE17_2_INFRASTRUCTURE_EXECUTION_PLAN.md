# Phase 17.2 — Isolated Infrastructure Execution Plan

**Date:** 2026-12-03  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Branch:** `socialapp` @ `d2f6d08` (pending Phase 17.1-R commit execution)  
**Target Status:** **PREPARED ONLY — DO NOT EXECUTE WITHOUT APPROVAL & WSL2 REPAIR**  
**Monetization Phase 2:** **NO-GO** · **Production Deployment:** **UNAUTHORIZED** · **Release:** `1.2.22` (unchanged)

---

## 1. Purpose & Isolation Guarantees

Phase 17.2 establishes local execution parity for PostgreSQL migrations/timeouts, Redis/Celery runtime, Playwright Chromium automation tests, Docker container smoke validation, and Desktop launcher/version metadata — **strictly isolated** from the separate `Applyxaipro` project and from the default `docker-compose.yml` ports (`5432`, `6379`, `8000`).

### 1.1 Port Allocation & Live Availability Audit (Verified 2026-12-03)

| Service | Proposed Binding | Live Probe Result | Isolation Status |
|---|---|---|---|
| **ApplyX AI PostgreSQL (`applyxainew-dev`)** | `127.0.0.1:5435 -> 5432` | `AVAILABLE` | Loopback-only; avoids `5432` and `Applyxaipro` `5434` |
| **ApplyX AI Redis (`applyxainew-dev`)** | `127.0.0.1:6380 -> 6379` | `AVAILABLE` | Loopback-only; avoids `Applyxaipro` `6379` |
| **ApplyX AI Backend API** | `127.0.0.1:8010` | `IN_USE` (PID `20436` — ApplyX AI API) | Existing ApplyX AI dev backend |
| **ApplyX AI Frontend Vite** | `127.0.0.1:5173` | `IN_USE` (PID `8252` — ApplyX AI Vite) | Existing ApplyX AI dev frontend |
| **`Applyxaipro` Reserved Ports (NEVER TOUCH)** | `5434`, `6379`, `8000` | Currently `AVAILABLE` (stopped externally) | Explicitly excluded from all configs, tests, and Celery workers |

---

## 2. Prerequisites Before Running M17.2

1. **Phase 17.1-R Owner Approvals:** Signed approval for Option B1 doc disposition, Waves A / B+C commit plan, and scratch cleanup.
2. **WSL2 Kernel & Docker Desktop Repair (Owner Workstation Action):**
   - Observed blocker in Phase 17.1-R: `wsl --status` returned exit `-444` (`The WSL 2 kernel file is not found. To update or restore the kernel please run 'wsl --update'.`), causing `docker info` to fail (`Docker Desktop is unable to start`).
   - Required remediation:
     1. Run `wsl --update` in an elevated PowerShell terminal.
     2. Confirm `wsl --status` reports `Default Version: 2` cleanly (`EXIT=0`).
     3. Configure Docker Desktop **Settings → Resources → Advanced → Disk image location** onto `D:\Docker\data` (`3.96 TB` free vs `155.4 GB` free on `C:`).
     4. Start Docker Desktop and verify `docker info` exits `0`.

---

## 3. Isolated Docker Compose Specification (Plan Only — Not Created/Provisioned Yet)

Create an isolated development override or dedicated compose file (e.g., `docker-compose.dev-infra.yml`, keeping `docker-compose.yml` & `docker-compose.staging.yml` clean unless explicitly modified under M17.2):

- **Docker Compose Project Name:** `applyxainew-dev` (`COMPOSE_PROJECT_NAME=applyxainew-dev`)
- **Dedicated Network:** `applyxainew-dev-net` (bridge, non-default)
- **Dedicated Named Volumes (isolated from staging/other projects):**
  - `applyxainew-dev-pgdata`
  - `applyxainew-dev-redisdata`
- **Services:**
  - `postgres`:
    - Image: `postgres:16.11-alpine`
    - Ports: **`127.0.0.1:5435:5432`** (localhost-only binding; never `0.0.0.0`)
    - Database: `applyxai_test` (dedicated disposable PostgreSQL test DB; separate from dev SQLite `storage/applyxai.db`)
    - Healthcheck: `pg_isready -U applyxai_dev -d applyxai_test`
  - `redis`:
    - Image: `redis:7.4.2-alpine`
    - Ports: **`127.0.0.1:6380:6379`** (localhost-only binding)
    - Healthcheck: `redis-cli ping`
- **Test Connection Environment Variables (Disposable Run Scope Only):**
  - `TEST_POSTGRES_URL=postgresql+psycopg://applyxai_dev:<ephemeral_local_pw>@127.0.0.1:5435/applyxai_test`
  - `REDIS_URL=redis://127.0.0.1:6380/0`
  - `RATE_LIMIT_STORAGE_URL=redis://127.0.0.1:6380/1`
  - Never modify `.env` permanently to point dev API at disposable test DB unless intentionally switching dev DB.
  - Keep all protected flags disabled (`OUTREACH_AUTOMATION_ENABLED=false`, `JOB_DISCOVERY_ENABLED=false`, `BROWSER_WORKERS_ENABLED=false`, `TENANT_ENFORCEMENT=false`, `PLAYWRIGHT_RUNTIME_ENABLED=false`, `PLAYWRIGHT_SCREENSHOTS_ENABLED=false`, `DESTINATION_INTEGRATIONS_ENABLED=false`).

---

## 4. Playwright Chromium & Frontend E2E Parity Plan

1. **Install Chromium inside project `venv` (local workstation or staging image):**
   ```powershell
   cd D:\xampp\htdocs\applyxainew
   .\venv\Scripts\python.exe -m playwright install chromium
   ```
   - Verify `PLAYWRIGHT_BROWSERS_PATH` resolves without storing multi-hundred-MB caches on `C:` if storage policy prefers `D:\playwright-browsers` (`PLAYWRIGHT_BROWSERS_PATH=D:\playwright-browsers`).
2. **Verify all 13 tests in `backend/tests/test_playwright_runtime.py` pass with `0` skips** (`9` existing mocked/unit + `4` live Chromium launch/context/download tests).
3. **Verify frontend Playwright E2E (`frontend/e2e/smoke.spec.ts`):**
   - Run against local dev backend (`http://127.0.0.1:8010`) + Vite (`http://127.0.0.1:5173`) using dedicated seeded test credentials (no real external emails or live job submissions).

---

## 5. Desktop Launcher Portability & Version Metadata Reconciliation Plan

Do **not** increment `VERSION` (`1.2.22`) or rebuild/upload installers without separate owner release authorization. Under M17.2 preparation:

1. **Portable Desktop Launcher (`dist/ApplyXAI-Launch.bat` & `scripts/build_desktop.ps1`):**
   - Current `dist/ApplyXAI-Launch.bat` on disk hardcodes broken pre-move path `C:\xampp\htdocs\applyxainew\dist\win-unpacked\ApplyXAI.exe`.
   - Update `scripts/build_desktop.ps1` launcher generation (lines `169–176`) to emit a **portable** batch launcher deriving root from `%~dp0..` (removing trailing backslash):
     ```bat
     @echo off
     for %%I in ("%~dp0..") do set "APPLYXAI_PROJECT_ROOT=%%~fI"
     rem Do not set APPLYXAI_DESKTOP_LOCAL=1 (forces Vite public site).
     set APPLYXAI_API_URL=http://127.0.0.1:8010
     set APPLYXAI_CLOUD_API=http://127.0.0.1:8010
     start "" "%~dp0win-unpacked\ApplyXAI.exe"
     ```
   - Refresh the local `dist\ApplyXAI-Launch.bat` file to point cleanly to `%~dp0win-unpacked\ApplyXAI.exe` (`D:\xampp\htdocs\applyxainew`).
2. **Desktop Version Metadata Reconciliation (`AUDIT-DEEP-010` & Lockfile Drift):**
   - `VERSION`: `1.2.22` (authoritative).
   - `desktop/package.json`: `"version": "1.2.22"`.
   - `desktop/package-lock.json`: currently `"version": "1.2.21"` at top-level `version` and `packages[""].version` → sync via `npm install --package-lock-only` in `desktop/` (keeps dependencies locked while updating header version to `1.2.22`) and add lockfile version sync to `scripts/build_desktop.ps1`.
   - `agent/VERSION.txt`: currently `1.1.8` → reconcile with `VERSION` (`1.2.22`) or explicitly align `agent/version.py` deprecation path per `AUDIT-DEEP-010`.
   - Reconcile stale `dist\win-unpacked\resources\agent-worker*.exe` (`75,639,518` B, Oct 30) vs `dist\agent-worker-v1.2.22.exe` (`78,345,225` B, Dec 1) only during the next authorized desktop build.

---

## 6. M17.2 Validation Exit Criteria (Post-Execution Targets)

When M17.2 is authorized and executed after WSL2/Docker repair:

1. `docker info` exits `0` with Docker storage confirmed on `D:`.
2. `docker compose -p applyxainew-dev` Postgres (`127.0.0.1:5435`) and Redis (`127.0.0.1:6380`) reach `healthy`; zero traffic sent to `5434`, `6379`, or `8000`.
3. `.\venv\Scripts\python.exe -m pytest backend/tests/test_migrations.py backend/tests/test_statement_timeout.py -v` passes against `TEST_POSTGRES_URL` (`0` skips).
4. `.\venv\Scripts\python.exe -m pytest backend/tests/test_playwright_runtime.py -v` passes all `13` tests (`0` skips).
5. `$env:REQUIRE_DOCKER_VALIDATION="1"; .\venv\Scripts\python.exe -m pytest backend/tests/test_staging_container_config.py -v` passes (`0` skips), plus Phase 16.4 runtime Docker build/boot checks pass (`M17.3` readiness).
6. Full `backend/tests`, `tests`, `frontend` (`typecheck`, `test`, `test:e2e`), and `desktop` (`tsc --noEmit`) exit `0`.
