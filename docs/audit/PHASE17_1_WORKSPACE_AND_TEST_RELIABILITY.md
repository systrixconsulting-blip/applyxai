# Phase 17.1 — Workspace Hygiene, Backup & Test Reliability Audit

**Date:** 2026-12-03  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Branch:** `socialapp`  
**Baseline commit (`HEAD`):** `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` (`d2f6d08`)  
**Current release (`VERSION`):** `1.2.22`  
**Database migration (`alembic`):** `0052` (`20261203_0052_destination_permissions.py`)  
**Scope:** M17.1-A, M17.1-B, M17.1-C, M17.1-D, M17.1-G, M17.1-H (and incidental flaky domain-challenge ordering fix caught during M17.1-G)  
**Verdict:** **PASS WITH LIMITATIONS**

---

## 1. Executive Summary

Phase 17.1 stabilized workspace protection and test suite determinism on `D:\xampp\htdocs\applyxainew` without altering protected feature flags (`false` by default), without bumping release `1.2.22`, without running destructive Git operations, and without touching the co-located `Applyxaipro` stack (`:5434`, `:6379`, `:8000`).

Before touching any source file, a complete verified backup (`320` files, `2,451,371` bytes, `0` SHA-256 mismatches, `0` sensitive/DB files included) was written to `D:\backups\applyxainew\phase17_1_pre_remediation_20261203`.

Four deterministic test-suite defects were diagnosed and remediated at root cause:

1. **M17.1-B (`test_auth_api.py::test_reused_refresh_token_revokes_every_session`):** `fastapi==0.165.0` pulled `starlette==1.10.0` + `httpx2==2.17.0`. `httpx2._cookies.IndexedCookieJar` emits host/empty-domain (`""`) cookies **before** `domain="testserver.local"`, causing `api.cookies.set(REFRESH_COOKIE, stolen, path="/api/auth")` after a `Set-Cookie` response to send `stolen; new`. Starlette's last-value-wins cookie parser read `new` instead of `stolen`, returning `200` instead of `401`. Fixed in test helper `_replace_cookie(...)` by deleting existing cookie entries prior to re-setting; backend token rotation and reuse revocation (`backend/app/services/auth_service.py`) had **no** security defect.
2. **M17.1-C (`playwright_runtime.py` & `test_playwright_runtime.py`):** Failed `playwright.chromium.launch()` left `playwright = sync_playwright().start()` running (leaking both the Playwright Node driver process and a live Windows `ProactorEventLoop`, crashing downstream `pytest-asyncio` tests) and `subprocess.run(..., text=True)` failed decoding Playwright UTF-8 error output under Windows `cp1252` (`0x90`). Fixed `playwright_runtime.py` cleanup guarantees, added `try...finally: runtime.shutdown()` to `playwright_worker.py`, forced `encoding="utf-8", errors="replace"`, added 6 mocked/real-driver lifecycle tests, and gated only the 4 real-Chromium tests with explicit skips.
3. **M17.1-D (`test_staging_container_config.py`):** Added explicit Docker CLI + `docker compose version` environment gating (`_ensure_docker_compose()`) that skips locally with an explicit reason when Docker/Compose is absent, **fails** when `REQUIRE_DOCKER_VALIDATION` is truthy (`1`/`true`/`yes`/`on`), and never masks real `docker compose config` errors.
4. **Bonus Race Fix (`backend/app/services/domain_service.py`):** Full-suite validation uncovered an intermittent failure in `test_admin_domains.py::test_challenge_expiry_mismatch_and_one_time_mock_verification` (`CHALLENGE_EXPIRED` vs `VERIFICATION_FAILED`). Two challenges created inside the same Windows clock tick had identical `created_at` timestamps; `_current_challenge` now deterministically orders `PENDING` before `CONSUMED`/`EXPIRED`/`REVOKED`.

All five M17.1-G regression commands completed cleanly with **exit code `0`**, **0 failed**, **0 teardown errors**, and **0 leaked event-loop warnings**.

---

## 2. M17.1-A — Workspace Protection & Git Inventory (Before vs. After)

### 2.1 Why `git status --short` Reported 321 vs. 389 Paths

At M17.1 start, `git status --short` collapsed **9 untracked directories** containing **77 individual files** into 9 directory lines (`321 - 9 + 77 = 389`):
- `.tmp-asar-extract/` (`18` non-ignored files; ignored `node_modules/` inside excluded by `.gitignore`)
- `backend/docker/` (`7` files)
- `deploy/` (`2` files)
- `docs/audit/` (`30` files — includes `PHASE17_0_DEVELOPMENT_READINESS.md`)
- `docs/monetization/` (`16` files)
- `docs/planning/` (`1` file — `PHASE17_IMPLEMENTATION_PLAN.md`, raising collapsed count from `320` in 17.0 to `321`)
- `frontend/src/pages/executions/` (`1` file)
- `frontend/src/pages/internal/` (`1` file)
- `frontend/test-results/` (`1` file)

### 2.2 Before-and-After Git Inventory

| Snapshot | `git status --short` | `git status --porcelain=v1 -uall` | ` M` (Tracked Mod) | ` D` (Deleted) | `??` (Untracked) | Notes |
|---|---:|---:|---:|---:|---:|---|
| Phase 17.0 baseline | 320 | — | — | — | — | Before `docs/planning/PHASE17_IMPLEMENTATION_PLAN.md` |
| **Pre-M17.1 baseline (verified)** | **321** | **389** | **70** | **47** | **272** | Captured before any M17.1 source edit |
| Post-M17.1 code/doc edits (before new deliverables) | 322 | 390 | 71 | 47 | 272 | Added ` M backend/tests/test_auth_api.py` (all other edited files were already ` M` or `??`) |
| **Final M17.1 state (incl. 4 deliverables)** | **322** | **394** | **71** | **47** | **276** | Adds 3 `docs/audit/PHASE17_1_*.md` + 1 `docs/planning/PHASE17_1_*.md` inside already-collapsed untracked dirs |

Note on ` M` paths: of the `71` tracked ` M` files, **`55` carry content diffs** and **`16` are CRLF/index-stat-only (`0` diff lines vs `HEAD`)** (detailed in `docs/audit/PHASE17_1_GIT_RECONCILIATION.md`).

### 2.3 Sensitive Files, Runtime Databases & Scratch Artifacts (Excluded from Git & Backup)

| Category | Paths Identified on Disk | Size / Observed State | Git Tracking Status | Backup Inclusion |
|---|---|---|---|---|
| Secrets / Local Config | `.env` (`1,555` B), `user_config.json` (`1,125` B) | Active dev secrets/config | Ignored via `.gitignore` | **Excluded** |
| Local SQLite Databases | `storage/applyxai.db` (`32,825,344` B), `backend/storage/applyxai.db` (`647,168` B) | Active local SQLite dev DBs | Ignored via `.gitignore` | **Excluded** |
| Logs & Python/Desktop Builds | `logs/`, `venv/`, `desktop/resources/`, `dist/` | Local runtime/build outputs | Ignored via `.gitignore` | **Excluded** |
| Untracked Scratch Artifacts | `.tmp-asar-extract/` (`18` tracked-eligible files, `2026-12-03`), `celerybeat-schedule.{bak,dat,dir}` (`95` / `4,120` / `95` B, `2026-10-19`), `frontend/test-results/.last-run.json` (`45` B, `2026-10-30`) | `22` untracked files | **Untracked (`??`), not ignored yet** | **Excluded** (preserved untouched in working tree) |

### 2.4 Local Recoverable Backup Verification (`D:`)

- **Backup path:** `D:\backups\applyxainew\phase17_1_pre_remediation_20261203`
- **Artifacts written:**
  - `GIT_BASELINE.txt`, `git_status_short.txt`, `git_status_uall.txt`, `deleted_paths_manifest.txt` (`47` deleted paths; contents preserved in `HEAD` `d2f6d08`)
  - `patches/tracked_modified.patch` (`166,423` B) and `patches/tracked_deleted_from_HEAD.patch`
  - `modified_tracked/` (`70` tracked modified files copied verbatim)
  - `untracked_source/` (`250` untracked source/doc/config/test files = `272` total `??` minus `22` scratch artifacts)
  - `BACKUP_MANIFEST.json`, `BACKUP_SHA256.txt`
- **Integrity verification result:** `320` backed-up source files (`70 + 250`), `2,451,371` total bytes, `VERIFIED_FILES=320`, `MISMATCHES=0`, `SENSITIVE_IN_BACKUP_COUNT=0`.

---

## 3. Root-Cause Analyses & Remediations

### 3.1 M17.1-B — Refresh-Token Reuse Detection Regression (`backend/tests/test_auth_api.py`)

- **Observed failure:** `backend/tests/test_auth_api.py::test_reused_refresh_token_revokes_every_session` failed with `assert 200 == 401` on `POST /api/auth/refresh`.
- **Environment:** Python `3.12.10`, `fastapi==0.165.0`, `starlette==1.10.0`, `httpx==0.29.0`, `httpx2==2.17.0` (`starlette.testclient` imports `httpx2 as httpx` when installed).
- **Root cause:**
  1. Login and initial refresh via `TestClient(base_url="http://testserver")` stored `applyxai_refresh=<rotated_token>` in `httpx2._cookies.IndexedCookieJar` under `domain="testserver.local"`, `path="/api/auth"`.
  2. Calling `api.cookies.set("applyxai_refresh", stolen, path="/api/auth")` without clearing or matching the `testserver.local` domain created a **second** cookie entry in the same jar under `domain=""` (`"applyxai_refresh"` existed twice with distinct domains).
  3. Inspection of outgoing request headers confirmed `httpx2`'s `IndexedCookieJar._matching_domains()` returned `""` **before** `"testserver.local"`, serializing `Cookie: applyxai_refresh=<stolen>; applyxai_refresh=<rotated_token>`.
  4. Starlette's `cookie_parser` iterates semicolon-delimited pairs left-to-right into a Python `dict`, so the second (`<rotated_token>`) overwrote `<stolen>`. The backend legitimately validated `<rotated_token>` and returned `200`. (In older `httpx` with `http.cookiejar.CookieJar`, insertion order happened to emit `"testserver.local"` before `""`, masking the duplicate-cookie bug in the test.)
- **Backend security audit (`backend/app/services/auth_service.py`, `backend/app/api/auth.py`, `backend/app/core/cookies.py`):**
  - Verified independently that `rotate_refresh_session`:
    - Hashes tokens with SHA-256 (`hash_refresh_token`).
    - Rejects expired, revoked, or missing refresh rows (`401`).
    - On replay of an already-rotated token (`session.revoked_at is not None` or `replaced_by_id is not None`), sets `revoked_at` on **all** active `RefreshSession` rows (`RefreshSession.user_id == session.user_id`), clears `token_version` / bumps user session revocation where required, and revokes linked `AgentDevice` rows (`revoked_at`).
    - Leaves other users' sessions and `AgentDevice` rows untouched.
    - Enforces `httponly=True`, `samesite="lax"`, `path="/api/auth"`, `secure=settings.cookie_secure` (`max_age = refresh_token_expire_days * 86400`).
  - **No backend security defect exists.**
- **Test remediation (`backend/tests/test_auth_api.py`):**
  - Added `_replace_cookie(client, name, value, path="/")` which deletes existing jar entries via `client.cookies.delete(name)` before calling `client.cookies.set(...)`, eliminating duplicate domain entries. Applied across `test_logout_ends_session`, `test_reused_refresh_token_revokes_every_session`, `test_logout_all_invalidates_existing_access_tokens`, and `test_password_reset_flow_ends_sessions_and_changes_password`.
  - Updated `test_reused_refresh_token_revokes_every_session` to explicitly assert a single `applyxai_refresh` cookie in the jar and verify (without printing token values) that the outgoing `Cookie` header contains the stolen token rather than the rotated token.
  - Added deterministic regression tests covering all 8 required scenarios:
    1. `test_reused_refresh_token_from_separate_client_isolates_unrelated_users` (multi-client replay using a clean second `TestClient`, verifying victim session + `AgentDevice` revocation while unrelated user Bob remains active).
    2. `test_expired_refresh_token_is_rejected` (DB `expires_at` past expiry rejected with `401` and clears cookie).
    3. `test_malformed_and_missing_refresh_tokens_are_rejected` (missing, empty, truncated, and invalid-signature/garbage values rejected with `401`).
    4. `test_refresh_cookie_security_attributes_preserved` (verifies `HttpOnly`, `SameSite=lax`, `Path=/api/auth`, `Max-Age` attributes on login and rotation).
- **Verification:** `.\venv\Scripts\python.exe -m pytest backend/tests/test_auth_api.py -q --tb=line` → **29 passed, 0 failed**.

### 3.2 M17.1-C — Playwright Runtime Lifecycle & Windows Subprocess Decoding

- **Files modified:**
  - `backend/app/services/playwright_runtime.py`
  - `backend/app/playwright_worker.py`
  - `backend/tests/test_playwright_runtime.py`
- **Root causes:**
  1. **Leaked Playwright driver & `ProactorEventLoop`:** `PlaywrightRuntime.launch()` started `sync_playwright().start()` before `playwright.chromium.launch(...)`. When Chromium was absent (or launch failed), `launch()` raised before assigning `_state["playwright"]`, so `runtime.shutdown()` became a no-op and never called `playwright.stop()`. On Windows, the Playwright sync greenlet left a live Node driver subprocess and active `ProactorEventLoop` bound to the main thread, breaking subsequent `pytest-asyncio` tests (`test_tailored_resume_limits.py`) with `RuntimeError: Cannot run the event loop while another loop is running`.
  2. **Uncleaned worker shutdown:** `backend/app/playwright_worker.py` executed jobs without wrapping `runtime.shutdown()` in `try ... finally`.
  3. **Windows `cp1252` decode crash:** `test_worker_process_completes_one_mock` invoked `subprocess.run(..., text=True)` without explicit `encoding="utf-8"`, crashing Python's background `_readerthread` with `UnicodeDecodeError: 'charmap' codec can't decode byte 0x90` on Playwright CLI UTF-8 box-drawing characters.
- **Remediations implemented:**
  - Tracked both `manager` (`sync_playwright()`) and `playwright` in `PlaywrightRuntime._state`, with safe helper `_stop_driver(...)` calling `playwright.stop()` and falling back to `manager.__exit__(...)` when `start()` itself fails partway.
  - Wrapped `launch()` initialization in `try ... except BaseException`, guaranteeing driver/browser cleanup while preserving `KeyboardInterrupt`, `asyncio.CancelledError`, `TimeoutError`, and runtime errors.
  - Made `open_context()` clean up newly created temporary `download_dir` if `new_context(...)` raises, and ensured `open_marked_page()` and `save_download()` close pages cleanly on error.
  - Made `close_context()` and `shutdown()` strictly idempotent with `try ... finally` so individual close errors never prevent closing remaining contexts, browsers, temp dirs, or stopping the driver.
  - Wrapped `backend/app/playwright_worker.py` execution in `try ... finally: runtime.shutdown()`.
  - Updated `backend/tests/test_playwright_runtime.py`:
    - Added cached `_chromium_availability()` probe that skips **only** the 4 tests genuinely requiring the Chromium binary when `"Executable doesn't exist"` is raised (propagating all other launch/init bugs).
    - Replaced `text=True` with `encoding="utf-8", errors="replace"` in subprocess tests.
    - Added 6 mocked & driver-lifecycle regression tests:
      - `test_launch_failure_stops_playwright_and_prevents_event_loop_leak`
      - `test_launch_init_failure_exits_context_manager`
      - `test_launch_preserves_cancellation_and_timeout_while_cleaning_up`
      - `test_open_context_failure_cleans_temporary_download_dir`
      - `test_shutdown_is_idempotent_and_cleans_partial_contexts_despite_errors`
      - `test_worker_subprocess_utf8_decoding_on_windows_failure`
- **Verification:** `.\venv\Scripts\python.exe -m pytest backend/tests/test_playwright_runtime.py -q --tb=line` → **9 passed, 4 skipped (Chromium binary absent)**; 0 leaked loops on downstream `pytest-asyncio` tests.

### 3.3 M17.1-D — Docker-Dependent Test Reliability (`backend/tests/test_staging_container_config.py`)

- **File modified:** `backend/tests/test_staging_container_config.py`
- **Root cause:** `test_rendered_compose_config_hides_secret_values_and_internal_ports` invoked `docker compose` unconditionally, failing with `FileNotFoundError` when Docker Desktop/CLI is absent locally.
- **Remediation implemented:**
  - Added `_ensure_docker_compose()` checking `shutil.which("docker")` and `docker compose version` (`encoding="utf-8", errors="replace"`).
  - If `REQUIRE_DOCKER_VALIDATION` env var is truthy (`1`/`true`/`yes`/`on`), missing Docker CLI or missing Compose v2 plugin **fails** (`pytest.fail(...)`) instead of skipping.
  - Otherwise, skips explicitly with the exact missing prerequisite (`Docker CLI is not installed locally...` or `Docker Compose v2 plugin is unavailable...`).
  - Once both prerequisites pass, any failure in `docker compose -f docker-compose.staging.yml --env-file ... config` **always fails the test** and is never skipped.
  - Preserved all static staging YAML/env/Nginx/entrypoint tests and added 3 regression unit tests:
    - `test_docker_check_skips_locally_when_cli_missing_and_fails_when_mandatory`
    - `test_docker_check_handles_missing_compose_plugin`
    - `test_compose_config_defect_fails_and_is_never_skipped`

### 3.4 Bonus Flaky Bug Discovered & Fixed (`backend/app/services/domain_service.py`)

- **Observed failure during initial M17.1-G run:** `backend/tests/test_admin_domains.py::test_challenge_expiry_mismatch_and_one_time_mock_verification` intermittently returned `CHALLENGE_EXPIRED` instead of `VERIFICATION_FAILED`.
- **Root cause:** `_current_challenge()` ordered exclusively by `InstituteDomainChallenge.created_at.desc()`. When two verification challenges for the same domain were created within the same clock tick (`first.created_at == second.created_at`), SQLite returned the older `REVOKED` challenge before the newly issued `PENDING` challenge.
- **Fix:** Ordered `_current_challenge()` by status priority (`PENDING` -> `0`, `CONSUMED` -> `1`, `EXPIRED` -> `2`, others -> `3`), then `created_at.desc()`, then `expires_at.desc()`. Added deterministic regression test `test_current_challenge_prefers_pending_over_revoked_with_identical_timestamps` in `backend/tests/test_admin_domains.py`.
- **Verification:** `test_admin_domains.py` passed `5/5` consecutive runs (`9/9` tests each run).

---

## 4. M17.1-G — Full Regression Validation Results

All commands were executed post-remediation against isolated temporary SQLite databases with protected feature flags left disabled and `Applyxaipro` untouched:

| Suite | Exact Command | Working Dir | Exit Code | Duration | Passed | Failed | Errors | Skipped |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **Backend** | `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | `D:\xampp\htdocs\applyxainew` | **0** | 338.28s | **745** | 0 | 0 | **7** |
| **Root Engine & Agent** | `.\venv\Scripts\python.exe -m pytest tests -q --tb=line` | `D:\xampp\htdocs\applyxainew` | **0** | 61.56s | **394** | 0 | 0 | **1** |
| **Frontend Typecheck** | `npm run typecheck` | `D:\xampp\htdocs\applyxainew\frontend` | **0** | 3.78s | pass | 0 | 0 | 0 |
| **Frontend Vitest** | `npm test` | `D:\xampp\htdocs\applyxainew\frontend` | **0** | 61.50s | **166** (36 files) | 0 | 0 | 0 |
| **Desktop Typecheck** | `npx tsc --noEmit` | `D:\xampp\htdocs\applyxainew\desktop` | **0** | 6.83s | pass | 0 | 0 | 0 |

### Environment-Gated Skip Inventory (8 Total Across Backend & Root — 0 Unexplained)

| # | Test File & Case | Exact Skip Reason | Infra Needed to Unblock |
|---:|---|---|---|
| 1 | `backend/tests/test_migrations.py` (`1` test) | `TEST_POSTGRES_URL` not set | Disposable Postgres 15/16 DB (M17.2) |
| 2 | `backend/tests/test_statement_timeout.py` (`1` test) | `TEST_POSTGRES_URL` not set | Disposable Postgres 15/16 DB (M17.2) |
| 3–6 | `backend/tests/test_playwright_runtime.py` (`4` browser-executable tests) | Playwright Chromium executable missing in local venv (`Executable doesn't exist...`) | `playwright install chromium` on staging/test host (M17.2) |
| 7 | `backend/tests/test_staging_container_config.py::test_rendered_compose_config_hides_secret_values_and_internal_ports` | Docker CLI (`docker`) not installed locally (`REQUIRE_DOCKER_VALIDATION` unset) | Staging/CI host with Docker + Compose v2 (M17.2) |
| 8 | `tests/test_ai_connections.py:150` (`1` live test) | `OPENAI_API_KEY` not set (live AI marker) | Live key only in manual integration checks |

---

## 5. M17.1-H — Cross-Project & Protected Feature Isolation Verification

- **Applyxaipro untouched:** Verified `127.0.0.1:5434` (Postgres), `127.0.0.1:6379` (Redis), and `127.0.0.1:8000` (Backend) remained listening with unchanged PIDs before and after regression runs; zero test connections opened to `:5434`, `:6379`, or `:8000`.
- **ApplyX AI dev stack healthy:** `http://127.0.0.1:8010/api/health` (`200`) and `http://127.0.0.1:5173/` (`200`) verified healthy; zero orphan Playwright or Celery processes left running (`0` `playwright`/`chromium`/`celery` processes).
- **Protected flags & release state:** No feature flag defaults changed in `backend/app/core/config.py`; `VERSION` remains `1.2.22`; Alembic remains `0052`; Monetization Phase 2 remains **NO-GO**; production deployment remains **unauthorized**.

---

## 6. Files Modified During M17.1

| File | Change Type | Purpose |
|---|---|---|
| `backend/tests/test_auth_api.py` | Modified (` M`) | Cookie-jar helper `_replace_cookie`, token-reuse header verification, and 4 multi-user/expiry/malformed/attribute tests |
| `backend/app/services/playwright_runtime.py` | Untracked updated (`??`) | Driver/context/download_dir cleanup on failure, idempotent shutdown, cancellation/timeout preservation |
| `backend/app/playwright_worker.py` | Untracked updated (`??`) | `try ... finally: runtime.shutdown()` guard |
| `backend/tests/test_playwright_runtime.py` | Untracked updated (`??`) | Explicit Chromium-missing gating, Windows UTF-8 subprocess decoding, 6 lifecycle regression tests |
| `backend/tests/test_staging_container_config.py` | Untracked updated (`??`) | Docker CLI/Compose check (`REQUIRE_DOCKER_VALIDATION` aware) + 3 unit tests |
| `backend/app/services/domain_service.py` | Untracked updated (`??`) | Deterministic status-priority ordering in `_current_challenge()` |
| `backend/tests/test_admin_domains.py` | Untracked updated (`??`) | Regression test for identical-timestamp challenge tiebreaking |
| `docs/BACKLOG.md` | Modified (` M`) | Evidence-backed Wave 0 / M17.1 test & reconciliation status updates |
| `docs/MASTER_PLAN_TRACEABILITY.md` | Untracked updated (`??`) | Evidence-backed Stage 0/4/6/8 & WS-01/02/12 test note updates |
| `docs/audit/PHASE17_1_*.md`, `docs/planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md` | Created (`??`) | M17.1 required audit & commit approval deliverables |

---

## 7. Security Implications & M17.2 Prerequisites

- **Security:** Confirmed refresh-token reuse detection (`backend/app/services/auth_service.py`) correctly revokes all refresh sessions and `AgentDevice` bindings for the targeted user without touching unrelated users. No backend auth weakening was made.
- **Remaining Infrastructure Blockers & M17.2 Prerequisites:**
  1. Owner sign-off on `docs/planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md` (commit slices, 47 deleted doc dispositions, 22 scratch artifact dispositions).
  2. Provision isolated disposable PostgreSQL instance (`TEST_POSTGRES_URL`, **never** Applyxaipro `:5434`) to unblock `test_migrations.py` and `test_statement_timeout.py`.
  3. Run Docker Compose v2 validation (`REQUIRE_DOCKER_VALIDATION=1`) on staging/CI host with Docker installed.
  4. Install Playwright Chromium binary (`playwright install chromium`) in staging/CI test image to execute the 4 skipped live Chromium tests.
  5. Reconcile dependency pinning before Phase 17.2 staging deployment (see `docs/audit/PHASE17_1_DEPENDENCY_BASELINE.md`).
