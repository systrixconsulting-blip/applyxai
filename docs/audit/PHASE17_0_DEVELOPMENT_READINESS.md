# ApplyX AI — Phase 17.0: Development Resumption & System Readiness

**Date:** 2026-12-03  
**Phase:** Phase 17.0 — Development Resumption & System Readiness (audit & planning only)  
**Previous phase:** Phase 16.4 — Storage and release artifact management (`Z2` D–J executed)  
**Actual workspace path:** `D:\xampp\htdocs\applyxainew`  
**Decision:** **CONDITIONAL GO** (local development may resume with documented environment, source-control, and test-harness limitations; production deployment and Phase 2 checkout remain **NO-GO / UNAUTHORIZED**)

---

## 1. Development baseline

### 1.1 Workspace location and disk-space verification

The execution prompt names `C:\xampp\htdocs\applyxainew` (the pre-relocation path cited in Phase 16.4-Z1/Z2). On this workstation, `C:\xampp\htdocs\applyxainew` does **not** exist (`False`); the active repository lives at `D:\xampp\htdocs\applyxainew` (`True`).

| Drive | Volume / Free Space | Used Space | Free Bytes | Status |
| --- | --- | --- | --- | --- |
| `C:` | **150.29 GB free** | 87.53 GB | 161,370,603,520 | Healthy (exceeds 25 GB Phase 16.4 target) |
| `D:` | **3,688.74 GB free** | 37.09 GB | 3,960,755,417,088 | Healthy (hosts active repository) |

Disk-space exhaustion that blocked Phase 16.4 on the prior workstation layout is **resolved** on this machine.

### 1.2 Git baseline and uncommitted work

All 320 existing uncommitted changes were preserved intact (no reset, stash, clean, checkout, or overwrite was executed).

| Metric | Observed Value |
| --- | --- |
| Branch | `socialapp` tracking `origin/socialapp` |
| HEAD | `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` (`d2f6d08`, 2026-10-30) |
| HEAD commit message | `Ship campus portal, desktop app, outreach, and production close-out.` |
| Total `git status --short` entries | **320** (preserved) |

Breakdown of the 320 working-tree entries:

| Status | Area | Count | Contents / Scope |
| --- | --- | ---: | --- |
| `??` | `docs/` | 96 | Master plan, traceability, backlog, `monetization/`, `deep_enterprise_audit/`, `PHASE6`–`PHASE16.4` reports |
| `??` | `backend/` | 83 | Migrations `0041`–`0052`, multi-tenant domains, browser workers, job discovery, preparations, execution engine, destination permissions, staging Docker scripts/tests |
| ` D` | `docs/` | 43 | Historical root/guide docs deleted in working tree |
| ` M` | `backend/` | 39 | Core config, cookies, database, security, `main.py`, models, services, worker, requirements, tests |
| ` M` | `frontend/` | 14 | `App.tsx`, `session.tsx`, `LoginScreen.tsx`, `AppShell.tsx`, `endpoints.ts`, `types.ts`, admin/outreach/test updates |
| `??` | `frontend/` | 10 | Catalogue, Staff, InstituteDomains, Preparations, Executions, Internal pages, `test-results/` |
| ` M` | `tests/` | 4 | `test_challenges.py`, `test_driver_arch.py`, `test_manual_login_retry.py`, `test_naukri_apply_loop.py` |
| `??` | `scripts/` | 4 | `nginx/applyxai-edge.prepared.conf`, `nginx/staging.prepared.conf`, `upload_desktop_chunks.ps1`, `upload_desktop_until_done.ps1` |
| ` M` | `desktop/`, `docs/`, `scripts/` | 6 | `desktop/src/{apiBackendStore,autoUpdate}.ts`, `docs/README.md`, `docs/PHASE16_4_Z2...` (pre-existing + Z2 record), `scripts/{fetch_chromedriver,upload_agent}.ps1` |
| ` D` | Root / `desktop/` / `tests/` | 4 | `CONTRIBUTING.md`, `README.md`, `desktop/README.md`, `tests/fixtures/linkedin_profile/README.md` |
| ` M` | Root / `automation/` / `build/` / `modules/` | 7 | `.env.example`, `.gitignore`, `automation/sources/challenges.py`, `build/applyxai_agent_worker.spec`, `docker-compose.yml`, `modules/open_chrome.py`, `runAiBot.py` |
| `??` | Root scratch / staging config | 10 | `.dockerignore`, `.gitattributes`, `.tmp-asar-extract/`, `automation/linkedin_cards.py`, `celerybeat-schedule.{bak,dat,dir}`, `deploy/`, `docker-compose.staging.yml`, `tests/test_linkedin_cards.py` |

### 1.3 Existing roadmaps, audit reports, and milestone reconciliation

No standalone "Phase 17" specification exists anywhere in `docs/` (confirmed across all 142 documentation files). All Phase 16.1–16.4 documents explicitly kept Phase 17 on hold pending storage/container/staging gates. The authoritative approved planning baselines already present in the repository are:

1. **`docs/MASTER_PROJECT_PLAN.md`** (v1.0) & **`docs/MASTER_PLAN_TRACEABILITY.md`** — Program Stages 0–8 (`MP-S0` through `MP-S8`), Monetization capabilities (`MP-MON-01`–`14`), Workstreams (`MP-WS-01`–`12`).
2. **`docs/BACKLOG.md`**, **`docs/WAVE0_GOVERNANCE_HANDOFF.md`**, **`docs/COMMIT_SLICES.md`** — Waves 0–4 and slice-by-slice source-control recovery.
3. **`docs/monetization/PHASE_2_GATE_CLOSURE_REVIEW.md`** & **`docs/monetization/OPEN_DECISIONS.md`** — Phase 1 implementation closeout (acceptance pending) and **Phase 2 NO-GO** (Forms A–F unsigned; `OD-01`–`OD-23` mostly open).
4. **`docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md`** & **`16_FINAL_IMPLEMENTATION_ROADMAP.md`** — Full read-only production/enterprise audit (`AUDIT-DEEP-001`–`030`).
5. **`docs/MULTI_TENANT_TARGET_ARCHITECTURE.md`** & **`docs/PHASE6_EDGE_RUNBOOK.md`** — Hostname-based tenant architecture and edge DNS/TLS runbook.
6. **Phases 8–16.4 audit sequence**:
   - **Phase 8** (`0043`): Central browser execution foundation (`BROWSER_WORKERS_ENABLED=false`).
   - **Phase 9 / 9.1** (`0044`, `0045`): Job discovery & SSRF/robots/lease hardening (`JOB_DISCOVERY_ENABLED=false`).
   - **Phase 10 / 10.1–10.3** (`0046`, `0047`): Candidate application preparation, agent review, generated PDFs, PostgreSQL closure.
   - **Phase 11–13.1** (`0048`–`0051`): Unified application execution engine, Playwright loopback runtime, cancellation & event actors (`PLAYWRIGHT_RUNTIME_ENABLED=false`).
   - **Phase 14** (`0052`): Authorized destination integration registry & Fernet-encrypted candidate credentials (`DESTINATION_INTEGRATIONS_ENABLED=false`, `mock.applyxai.test` only, `linkedin.com`/`naukri.com` rejected/blocked).
   - **Phase 15 / 15.1** (**last completed software milestone**): Fail-closed production config, startup checks, PostgreSQL `statement_timeout`, operational alerts JSONL, 10-context local browser check, full green backend test closure on prior environment.
   - **Phase 16.1–16.3**: Static staging infrastructure (`docker-compose.staging.yml`, `backend/Dockerfile.staging`, `staging_secrets.py`, `worker_healthcheck.py`, `deploy/staging.env.example`).
   - **Phase 16.4 / Z2** (latest executed task): Docker runtime validation remains **BLOCKED** (no Docker engine); Z2 release artifact cleanup **D–J executed** on 2026-12-03 freeing 1,011,872,921 bytes (0.94 GB) while preserving A, B, C and all v1.2.22 artifacts.

---

## 2. Infrastructure readiness

| Component | Status | Observed Details |
| --- | --- | --- |
| **Docker Desktop & WSL** | **NOT AVAILABLE** | `docker` CLI not installed; `C:\Program Files\Docker`, `C:\ProgramData\Docker`, `$env:LOCALAPPDATA\Docker` all `False`; no Docker service; `wsl --status` exits 50. Blocks Phase 16.4 container build/runtime validation. |
| **PostgreSQL** | **NOT CONFIGURED FOR APPLYXAI** | No local ApplyXAI PostgreSQL service or `psql`/`pg_isready` binary on PATH; `TEST_POSTGRES_URL` is unset. Local `.env` uses SQLite (`DATABASE_URL=sqlite:///storage/applyxai.db`). *(Note: an unrelated `Applyxaipro` runtime runs `postgres.exe` on `127.0.0.1:5434` and uvicorn on `:8000` — untouched.)* |
| **Redis** | **NOT ISOLATED / NOT CONFIGURED** | No `redis-server`/`redis-cli` on PATH for ApplyXAI. Port `127.0.0.1:6379` is bound by an unrelated `Applyxaipro` `redis-server.exe` process and must not be shared. Local `.env` uses `RATE_LIMIT_STORAGE_URL=memory://` and omits `REDIS_URL` (falls back to `redis://localhost:6379/0` default if Celery is started). |
| **Celery worker & beat** | **IDLE (CONFIG VALID)** | `backend.app.worker.celery_app` imports cleanly and registers all 8 scheduled tasks (`abandon-stale-mock-interviews`, `candidate-daily-reports`, `close-stale-live-interviews`, `delete-expired-pairings`, `discover-jobs`, `outreach-automation-tick`, `reap-stale-runs`, `recover-browser-executions`). No worker/beat process is currently running. Root contains stale untracked `celerybeat-schedule.{bak,dat,dir}` from 2026-10-19. |
| **Backend API** | **RUNNING (DEV)** | Running on `http://127.0.0.1:8010` via `venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010` (`APP_ENV=development`). `/api/health` → 200 (`status: ok`, `version: 0.1.0`, `env: development`, `automation_poll: resume-idle-v2`); `/api/site/agent-release` → 200 (`1.2.22`); `/api/plans` → 200; `/api/docs` → 200; protected routes return `401`. *(Note: WatchFiles emits reload noise on `venv` site-packages and two reloader processes were spawned during startup.)* |
| **Frontend application** | **RUNNING (DEV)** | Node `v26.13.0`, npm `11.20.0` (CI pins Node 22). `frontend/node_modules` intact. Vite dev server listening on `http://127.0.0.1:5173/` (HTTP 200, proxying `/api` to `127.0.0.1:8010`). `npm run typecheck` exits 0; `npm test` passes 36/36 files. |
| **Desktop application** | **READY (SOURCE) / STALE LAUNCHER** | `desktop/node_modules`, `desktop/dist/main.js`, `desktop/dist/preload.js`, `desktop/resources/dist/index.html` exist. `npx tsc --noEmit` in `desktop/` exits 0. `desktop/src/productVersion.ts` is `1.2.22` (`PACKAGED_API_ORIGIN = "https://applyxai.com"`). **Broken path from C:→D: relocation**: `dist\ApplyXAI-Launch.bat` still points to `C:\xampp\htdocs\applyxainew`. |
| **Agent worker** | **READY (DEV CLI)** | `venv\Scripts\python.exe -m agent --help` exits 0 cleanly. Legacy `agent/VERSION.txt` (`1.1.8`) remains drifted from root `VERSION` (`1.2.22`). |
| **Browser automation** | **PARTIAL (NO PLAYWRIGHT CHROMIUM)** | System Chrome installed (`C:\Program Files\Google\Chrome\Application\chrome.exe`). `vendor\chromedriver.exe` present (`ChromeDriver 131.0.6778.87`, matches `vendor\CHROMEDRIVER_VERSION.txt`). `dist\win-unpacked\resources\chromedriver\chromedriver.exe` is `158.0.8127.88`. **Missing**: Playwright Chromium (`chromium_headless_shell-1255`) is absent in both `PLAYWRIGHT_BROWSERS_PATH` and `%LOCALAPPDATA%\ms-playwright`. |
| **Python environment** | **RECOVERED** | Prior `venv` broke after workspace relocation (`C:\Users\srajs\...\python.exe` missing, exit 103). Recreated cleanly with system Python `3.12.10` and installed `backend/requirements.txt`, `requirements.txt`, and `requirements-dev.txt`. Note: unpinned `httpx>=0.27,<1` resolved to `0.29.0`, exposing a cookie-domain mismatch in `test_auth_api.py`. |
| **Database migrations** | **AT HEAD (`0052`)** | `storage/applyxai.db` (84 tables) is at Alembic `0052 (head)` matching repository heads (`0052`). Historical SQLite `0040` constraint-`ALTER` limitation remains documented and expected (`test_migrations.py`). |
| **Storage cleanup impact** | **NO BREAKAGE** | Phase 16.4-Z2 (`D–J`) removed only duplicate installers/cache binaries; all active sources, `storage/applyxai.db`, `frontend/node_modules`, and kept v1.2.22 release files remain intact. Leftover untracked `.tmp-asar-extract/` directory exists at repo root. |

---

## 3. Desktop release integrity

SHA-256 checksums and file sizes were recomputed directly on disk; no release artifacts were rebuilt or modified.

| Artifact | Path | Bytes | SHA-256 | Integrity Notes |
| --- | --- | ---: | --- | --- |
| Versioned installer | `dist\ApplyXAI-Desktop-Setup-v1.2.22.exe` | 246,122,825 | `0D9FB1F089B474913D91C7149BB19506FEEB524493FDFBEC374925FC3FDD714C` | Present & verified |
| Installer blockmap | `dist\ApplyXAI-Desktop-Setup-v1.2.22.exe.blockmap` | 247,631 | — | Present |
| Stable installer alias | `dist\ApplyXAI-Desktop-Setup.exe` | 246,122,825 | `0D9FB1F089B474913D91C7149BB19506FEEB524493FDFBEC374925FC3FDD714C` | Byte-identical to versioned installer; no restoration needed |
| Windows ZIP archive | `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 | `84B6061411CA71A9EE73ECB8D0093F0A029ED8386DDE4DCB431D24117E745596` | Present; wraps `ApplyXAI-Desktop-Setup.exe` |
| Versioned worker | `dist\agent-worker-v1.2.22.exe` | 78,345,225 | `22EE57AC5A6ED53E5BCEB30A482979646DB470188DC639E229038F231A528290` | Present (2026-12-01 build) |
| Stable worker alias | `dist\agent-worker.exe` | 78,345,225 | `22EE57AC5A6ED53E5BCEB30A482979646DB470188DC639E229038F231A528290` | Byte-identical to `agent-worker-v1.2.22.exe` |
| Desktop resource worker | `desktop\resources\agent-worker-v1.2.22.exe` | 78,345,225 | `22EE57AC5A6ED53E5BCEB30A482979646DB470188DC639E229038F231A528290` | Byte-identical to `dist\agent-worker-v1.2.22.exe` |
| Unpacked app worker (discrepancy) | `dist\win-unpacked\resources\agent-worker.exe` & `agent-worker-v1.2.22.exe` | 75,639,518 | `88C8E0AF8675626D54B04A3AE2EBC2EB87CB0C29E057D4312A1F52CF877F9EC2` | Matches the 2026-10-30 build packaged inside the October installer rather than the 2026-12-01 `78.3 MB` worker |
| Unpacked desktop app | `dist\win-unpacked\ApplyXAI.exe` | 188,867,584 | — | Present |
| Dev launcher | `dist\ApplyXAI-Launch.bat` | 295 | — | **Broken path**: references `C:\xampp\htdocs\applyxainew` |
| Historical releases | `v1.2.13`–`v1.2.21` installers, blockmaps, `desktop-build-v1214`/`v1215` | — | — | Preserved intact post-Z2 |
| Build & upload scripts | `scripts\build_desktop.ps1`, `build_agent.ps1`, `upload_agent.ps1`, `upload_desktop_chunks.ps1`, `upload_desktop_until_done.ps1`, `desktop\electron-builder.yml` | — | — | Present. Note: `dist\upload-chunks\` is absent (only `upload-chunks.log` and `upload-url.txt` exist), `dist\latest.yml` is absent, `desktop\package-lock.json` still lists `1.2.21` vs `1.2.22`, and installers remain unsigned (`CSC_LINK` unset). |

---

## 4. Functional regression testing (observed results)

All backend tests ran against isolated in-memory / `tmp_path` SQLite with `Outbox` email capture and `memory://` rate limiting. No real job applications were submitted, no real emails were sent, and no production data was modified.

| Suite / Check | Command | Observed Result | Notes / Root Cause |
| --- | --- | --- | --- |
| **Backend full suite (unfiltered)** | `venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | **728 passed, 8 failed, 2 skipped, 2 teardown errors** (738 collected, exit `1`) | Failures: `test_reused_refresh_token_revokes_every_session` (1), `test_playwright_runtime.py` (4), `test_rendered_compose_config_hides_secret_values_and_internal_ports` (1), `test_tailored_resume_limits.py` (2 + 2 teardown errors caused by event-loop leak from Playwright launch failure). Skips: Postgres migration & statement-timeout (`TEST_POSTGRES_URL` unset). |
| **Backend suite (excluding missing Docker & Playwright Chromium)** | `venv\Scripts\python.exe -m pytest backend/tests --ignore=backend/tests/test_playwright_runtime.py -k "not test_rendered_compose_config_hides_secret_values_and_internal_ports" -q --tb=line` | **725 passed, 1 failed, 2 skipped, 0 errors** (728 collected, exit `1`) | Confirms `test_tailored_resume_limits.py` passes cleanly (5/5 in isolation) and isolates the single genuine code/dependency failure to `test_auth_api.py::test_reused_refresh_token_revokes_every_session`. |
| **Isolated auth reuse test (`APP_ENV=test` & default)** | `pytest backend/tests/test_auth_api.py::test_reused_refresh_token_revokes_every_session` | **1 failed** (`assert 200 == 401`) | `httpx 0.29.0` `TestClient` stores `Set-Cookie` under `domain="testserver.local"`, whereas `api.cookies.set(..., path="/api/auth")` creates a second cookie with `domain=""`, leaving the newer valid refresh cookie active. |
| **Isolated `test_tailored_resume_limits.py`** | `pytest backend/tests/test_tailored_resume_limits.py` | **5 passed** (exit `0`) | Proves the full-run failure/errors were strictly a cascade from Playwright's failed `sync_playwright().start()` loop. |
| **Isolated `test_staging_container_config.py`** | `pytest backend/tests/test_staging_container_config.py` | **14 passed, 1 failed** (exit `1`) | `test_rendered_compose_config...` calls `subprocess.run(["docker", ...])` without handling `FileNotFoundError` when `docker` is absent. |
| **Isolated `test_playwright_runtime.py`** | `pytest backend/tests/test_playwright_runtime.py` | **5 passed, 4 failed** (exit `1`) | Static safety/blocked-host checks pass; 4 browser-launch tests fail because Chromium binary is absent. |
| **Functional domain bundle (17 suites)** | `pytest` across auth (excl. cookie-jar test), isolation, profile, discovery, discovery hardening, resumes, resume/cover-letter AI, preparation, execution, cancellation, email isolation, AI service, agent connect, automation, browser executions, destination integration, beat schedule | **All passed** (exit `0`) | Confirms core business workflows remain green in SQLite isolation. |
| **Root engine / agent suite** | `venv\Scripts\python.exe -m pytest tests -q --tb=line` | **394 passed, 0 failed, 1 skipped** (395 collected, exit `0`) | Skipped: `tests/test_ai_connections.py:150` (`OPENAI_API_KEY` unset). |
| **Frontend TypeScript & Vitest** | `cd frontend && npm run typecheck && npm test` | **Typecheck exit 0; 36 files / 166 tests passed** (exit `0`) | `LoginScreen` a11y selector issue noted in Nov 2026 Master Plan is already fixed and passing. |
| **Frontend Playwright E2E** | `frontend/e2e/smoke.spec.ts` | **NOT RUN** | Requires `E2E_EMAIL`, `E2E_PASSWORD`, and Playwright Chromium binary. |
| **Desktop TypeScript** | `cd desktop && npx tsc --noEmit` | **Passed** (exit `0`) | No runtime Electron launch executed. |
| **Live local API & SPA smoke** | HTTP GET checks on `:8010` and `:5173` | **PASS** | `/api/health`, `/api/site/agent-release`, `/api/plans`, `/api/docs`, and `/` return `200`; `/api/auth/me`, `/api/admin/operations/diagnostics`, `/api/jobs`, `/api/applications` return `401` unauthenticated. |

---

## 5. Key blockers and risks before feature execution

1. **Dirty repository (320 uncommitted paths)**: Includes 47 deleted docs (`README.md`, `CONTRIBUTING.md`, etc.), 83 untracked backend modules/migrations (`0041`–`0052`), 96 untracked docs, leftover `.tmp-asar-extract/`, and `celerybeat-schedule.*`. Needs structured slice commits (`docs/COMMIT_SLICES.md` pattern) to avoid mixing Phase 17 work with Phases 1–16.
2. **Missing local runtime dependencies**: No Docker Engine / WSL, no local ApplyXAI PostgreSQL (`TEST_POSTGRES_URL` unset), no isolated Redis/Celery worker, and no Playwright Chromium binary installed.
3. **One active test failure (`httpx 0.29.0`) + two test-runner robustness defects**: `test_reused_refresh_token_revokes_every_session` fails on `httpx 0.29.0`; `test_playwright_runtime.py` poisons the event loop if Chromium is missing; `test_staging_container_config.py` crashes with `FileNotFoundError` instead of skipping when `docker` is missing.
4. **Governance & release gates unchanged**: Monetization Phase 1 formal human acceptance (Forms A–E) and `OD-01`–`OD-23` remain unsigned; **Phase 2 checkout remains NO-GO**; production deployment remains unauthorized (`APP_ENV=development` / `PAYMENT_PROVIDER=null` / migration drift findings from `AUDIT-DEEP-001`–`004` still govern production gating); hosted staging (Phase 16.2-R) awaits owner infrastructure.

---

## 6. Final decision

### **CONDITIONAL GO**

- **Allowed immediately:** Resume Phase 17 engineering on `D:\xampp\htdocs\applyxainew` starting with **Milestone M17.1 (Workspace Hygiene, Test Reliability & Source-Control Baseline)** and **M17.2 (Infrastructure Parity & Desktop Launcher Fix)** per `docs/planning/PHASE17_IMPLEMENTATION_PLAN.md`.
- **Blocked until prerequisites are supplied:** Docker container runtime validation (needs Docker Engine), PostgreSQL migration & `statement_timeout` tests (needs `TEST_POSTGRES_URL`), Playwright browser runtime & E2E verification (needs `playwright install chromium` + test creds), Monetization Phase 2 implementation (needs signed Form F), and any staging/production deploy.
