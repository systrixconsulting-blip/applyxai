# Phase 17.2 — Playwright Chromium Runtime & Frontend E2E Validation

**Execution Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp`
**Status:** **PASSED (0 CHROMIUM SKIPS · 0 FAILURES · ISOLATED D: CACHE & PORTS)**

---

## 1. Dedicated Browser Binary Cache (`D:\Playwright\applyxainew`)

Both Python Playwright (`1.65.3`) and Frontend `@playwright/test` (`1.64.1`) Chromium binaries were installed strictly onto **`D:\Playwright\applyxainew`** (`1,456.4 MB` total; `0` browser downloads stored in `%LOCALAPPDATA%\ms-playwright` on `C:`):

| Component | Package Version | Installed Browser Revision | Size (MB) |
|---|---|---|---|
| Python Playwright (`venv`) | `playwright==1.65.3` | `chromium-1255` (Chrome for Testing `159.0.8154.6`) + `chromium_headless_shell-1255` + `ffmpeg-1013` + `winldd-1007` | `742.6` |
| Frontend Playwright (`frontend/`) | `@playwright/test==1.64.1` | `chromium-1248` (Chrome for Testing `156.0.8078.4`) + `chromium_headless_shell-1248` | `713.8` |
| **Total dedicated cache** | — | **`D:\Playwright\applyxainew`** | **`1,456.4`** |

### Automatic Cache Path Resolution
- Updated `backend/app/services/playwright_runtime.py` (`configure_browsers_path()`) and `backend/tests/test_playwright_runtime.py` (`_chromium_availability()`) so that when `PLAYWRIGHT_BROWSERS_PATH` is unset or points at an empty directory (e.g., sandbox temp folder) and `D:\Playwright\applyxainew` contains installed `chromium*` directories, runtime resolves `D:\Playwright\applyxainew` automatically without touching `C:`. On Linux/CI where `D:\Playwright\applyxainew` does not exist, existing environment paths are untouched.
- Applied identical non-destructive detection in `frontend/playwright.config.ts`, plus `screenshot: "only-on-failure"`.

---

## 2. Backend Playwright Runtime Validation (`M17.2-F`)

Executed without manually exporting `PLAYWRIGHT_BROWSERS_PATH`:
```powershell
.\venv\Scripts\python.exe -m pytest backend/tests/test_playwright_runtime.py -v --tb=short
```
- **Result:** **15 passed, 0 skipped, 0 failed** (`22.30s`) — **all 4 previously skipped Chromium-dependent tests now pass**:
  - `test_browser_launch_isolation_and_download` (context isolation across `exec-a` / `exec-b`, isolated `localStorage` / `sessionStorage` / cookies, loopback download verified)
  - `test_mock_execution_is_simulated_and_not_submitted` (`simulated_confirmation=True`, never `submitted`)
  - `test_intervention_pauses_until_resolution` (human intervention pause/ack/resume against local mock server)
  - `test_worker_process_completes_one_mock` (real `backend.app.playwright_worker` subprocess with UTF-8 Windows decoding & clean shutdown)
- **Security & hygiene preserved:** External destinations (`https://www.linkedin.com/jobs`, `https://www.naukri.com/job`) blocked (`DESTINATION_BLOCKED`); `PLAYWRIGHT_RUNTIME_ENABLED` remains `false` by default; `0` orphan Chromium processes; `0` asyncio event-loop leaks; `0` teardown errors.

---

## 3. Isolated Frontend Playwright E2E Validation (`M17.2-I`)

Because owner dev servers occupy `127.0.0.1:8010` (`PID 20436`) and `127.0.0.1:5173` (`PID 8252`), E2E validation ran on dedicated temporary ports and an ephemeral temporary SQLite database in `%TEMP%`:
- Temporary backend: `uvicorn backend.app.main:app --host 127.0.0.1 --port 18011` (`APP_ENV=test`, protected flags `false`, seeded synthetic user `e2e_final_candidate@example.test` + `SearchConfig` + `ApplicationPreferences` + synthetic job `Senior Python Engineer`)
- Temporary frontend: Vite dev server (`VITE_DEV_PORT=15173`, `APPLYXAI_API_URL=http://127.0.0.1:18011` via `frontend/vite.config.ts`)
- Command: `npm run test:e2e` (`E2E_BASE_URL=http://127.0.0.1:15173`, expanded `frontend/e2e/smoke.spec.ts`)

### E2E Flow Coverage & Result
| Spec / Flow | Assertions Verified | Result |
|---|---|---|
| Unauthenticated route protection | `/app` and `/admin` redirect to `/login` | **Passed** (`2.0s`) |
| Authenticated candidate flow | Login → Welcome modal dismiss → Dashboard persistence across `page.reload()` → Master Profile (`/app/profile`) → Jobs (`/app/jobs`) → Applications (`/app/applications`) → Automation (`/app/automation`) → Role boundary redirects (`/admin`, `/institute`, `/internal` → `/app`) → Logout → `/login` + post-logout `/app/profile` block | **Passed** (`5.1s`) |
| **Total Playwright E2E (`chromium-1248`)** | **2 passed, 0 failed (`7.9s` Playwright / `9.34s` total)** | **PASSED** |

### Cleanup & Isolation Verification
- Temporary E2E API/Vite processes terminated cleanly after completion; `%TEMP%` DB/storage deleted; `frontend/test-results/` and `frontend/playwright-report/` cleaned (not committed).
- Verified `127.0.0.1:8010` (`PID 20436`), `127.0.0.1:5173` (`PID 8252`), `storage/applyxai.db`, and `Applyxaipro` ports remained completely undisturbed.
