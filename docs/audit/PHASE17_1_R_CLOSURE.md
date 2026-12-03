# Phase 17.1-R — Controlled Source-Control Reconciliation & Milestone Closure

**Date:** 2026-12-03  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Branch:** `socialapp`  
**Baseline Commit (`HEAD`):** `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` (`d2f6d08`)  
**Product Version (`VERSION`):** `1.2.22` (unchanged)  
**Database Migration (`alembic`):** `0052`  
**Authorized Commits Executed:** **None** (pending explicit owner approval on Option B1, Wave A / atomic Wave B+C commit plan, and scratch cleanup)  
**Final Gate Verdict:** **PASS WITH LIMITATIONS**

---

## 1. Executive Summary

Phase 17.1-R verified the Phase 17.1 baseline and backup integrity, audited cross-slice Python AST import dependencies across all dirty files, deepened domain verification challenge security coverage, discovered and ran newly available Docker Compose v5.8.1 validation (including `REQUIRE_DOCKER_VALIDATION=1`), captured Docker/WSL2 engine readiness blockers, re-ran all five regression suites cleanly after all code edits, and produced the isolated M17.2 infrastructure execution plan (`docs/planning/PHASE17_2_INFRASTRUCTURE_EXECUTION_PLAN.md`).

No commits, restores, deletions, version bumps, installer builds, container provisions, or remote pushes were executed because owner approval for Option B1, commit Waves A/B+C, and scratch cleanup remains pending.

---

## 2. Baseline & Backup Verification

### 2.1 Backup Integrity (`D:\backups\applyxainew\phase17_1_pre_remediation_20261203`)

- Re-verified `BACKUP_SHA256.txt` against disk using PowerShell `Get-FileHash -Algorithm SHA256`:
  - `BACKUP_TOTAL_LINES=320`
  - `VERIFIED=320`
  - `MISMATCHES=0`
  - `MISSING=0`
  - `UNPARSED=0`
- All `70` pre-M17.1 tracked modified files and `250` untracked source/doc/config files remain identically intact in backup without secrets or SQLite databases.

### 2.2 Working-Tree Reconciliation & Changes Since Phase 17.1 Report

| Snapshot | `git status --short` | `git status --porcelain=v1 -uall` | ` M` | ` D` | `??` | Delta Explained |
|---|---:|---:|---:|---:|---:|---|
| Phase 17.1 report (`PHASE17_1_WORKSPACE_AND_TEST_RELIABILITY.md`) | 322 | 394 | 71 | 47 | 276 | Post-M17.1 code/doc remediation + 4 Phase 17.1 docs |
| **Phase 17.1-R post-closure** | **326** | **400** | **71** | **47** | **282** | `+4` live local dev server log files created externally at `17:04–17:06` (`backend.log`, `backend.err.log`, `frontend/vite.log`, `frontend/vite.err.log`) + `+2` M17.1-R deliverables (`PHASE17_1_R_CLOSURE.md`, `PHASE17_2_INFRASTRUCTURE_EXECUTION_PLAN.md`) |

Changes inside existing untracked/modified paths since the Phase 17.1 report:
- `backend/app/services/domain_service.py` (`??`): `_current_challenge()` ordering refined + explicit `CHALLENGE_REVOKED` guard added in `verify_domain()`.
- `backend/tests/test_admin_domains.py` (`??`): 3 security regression tests added covering revoked, superseded, expired, consumed, and cross-tenant domain challenge scenarios.
- `backend.log` (`285` B), `backend.err.log` (`462` B), `frontend/vite.log` (`112` B), `frontend/vite.err.log` (`146` B): created externally when local dev servers restarted (`:8010` PID `20436`, `:5173` PID `8252`); must **not** be committed or deleted while active.

---

## 3. Approval Evidence & Commit Hashes

- **Commits executed in Phase 17.1-R:** **None** (`HEAD` remains `d2f6d08`).
- **Pending Owner Sign-Off Gates:**
  1. Option B1 documentation restoration/retargeting/deletion exact list (§4).
  2. Wave A (`Slice 1`, `Slice 10`) + Atomic `Wave B+C` (`Slices 2–9 + 11`) commit execution + `16` CRLF-noop index refresh (§5).
  3. `.gitignore` additions and deletion of the `22` verified scratch artifacts (§6).

---

## 4. Option B1 — Documentation Restoration & Deletion Audit (47 ` D` Files)

All `47` deleted paths in `HEAD` (`d2f6d08`) were inspected directly (content + headings + exact word-boundary reference scan across code and remaining docs). Exact partition (`12 + 5 + 30 = 47`):

### 4.1 Group A — Restore (`12` Unique or Code/Doc-Referenced Documents)

| # | Path | Lines | Justification for Restoration |
|---:|---|---:|---|
| 1 | `README.md` | 1 | Repository root entry point (blank in `d2f6d08`; referenced 13× across `docs/*`; restore & populate cleanly) |
| 2 | `desktop/README.md` | 48 | Unique 3-terminal Electron desktop development runbook (`:8010` / `:5173` / `desktop`) |
| 3 | `tests/fixtures/linkedin_profile/README.md` | 15 | Unique HTML modal fixture capture & dry-run guide referenced by test workflows |
| 4 | `docs/contributor-consent/contributors.md` | 36 | **Critical legal provenance:** Aug 2026 AGPL-3.0 -> MIT relicense & external contributor record (`NOTICE`) |
| 5 | `docs/legal.md` | 53 | Unique legal disclaimer, LinkedIn TOS compliance notice, warranty & liability terms |
| 6 | `docs/RELEASE_VERSION.md` | 17 | Unique concise `VERSION` bump + `scripts/build_desktop.ps1` release guide |
| 7 | `docs/DEVELOPMENT.md` | 180 | **Actively referenced in runtime UI errors:** `frontend/src/services/api.ts:105` & `frontend/src/features/LinkedInCapturedQuestions.tsx:30` |
| 8 | `docs/BILLING.md` | 24 | **Actively referenced in ops script:** `scripts/verify_production_ops.sh:35` |
| 9 | `docs/PRODUCTION_OPS.md` | 98 | **Actively referenced in deploy script:** `scripts/update_server.sh:60` |
| 10 | `docs/EMAIL.md` | 30 | Unique Hostinger `smtp.hostinger.com:465` / `noreply@applyxai.com` / `553 5.7.1` troubleshooting & DB override precedence |
| 11 | `docs/PARTNER_PAYOUT.md` | 23 | Unique admin KYC gate & RazorpayX `RAZORPAYX_ACCOUNT_NUMBER` payout workflow |
| 12 | `docs/INSTALLER.md` | 263 | Unique Inno Setup / NSIS desktop installer & manual install guide |

### 4.2 Group B — Retarget References / Preserve History Before Deletion (`5` Historical Audit Docs)

| # | Path | Lines | Active References / Replacement Target |
|---:|---|---:|---|
| 1 | `docs/AUDIT.md` | 257 | Cited in `docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md:18` & `docs/SITE_AUDIT_COMPARE.md:80` -> superseded by `00_MASTER_DEEP_AUDIT.md` |
| 2 | `docs/ARCHITECTURE_AUDIT.md` | 300 | Cited in `00_MASTER_DEEP_AUDIT.md:19` (note: regex scan confirmed prior `26`/`5` substring counts were false positives from `*_AUDIT.md` filenames; only explicit missing-file notes exist) -> superseded by `00_MASTER_DEEP_AUDIT.md` |
| 3 | `docs/SECURITY_AUDIT.md` | 44 | Superseded by `11_SECURITY_AUDIT.md` & `PHASE15_SECURITY_REVIEW.md` |
| 4 | `docs/SECURITY.md` | 93 | Superseded by `11_SECURITY_AUDIT.md` & `PHASE15_SECURITY_REVIEW.md` |
| 5 | `docs/AUTOMATION.md` | 152 | Engine hooks, event schema, run config & history import guide; consolidate unique hook details into `07_NAUKRI_LINKEDIN_AUTOMATION.md` or retain |

### 4.3 Group C — Verification of the `30` Remaining Deleted Docs

Direct inspection of headings and content in `HEAD` (`d2f6d08`) shows Group C splits into two sub-categories:

- **C1 — Purely Superseded / Zero Unique Active Info (`20` files — safe to accept deletion after owner approval):**
  - `CONTRIBUTING.md` (stale `community-version` branch rules; superseded by `WAVE0_GOVERNANCE_HANDOFF.md`)
  - `docs/API.md`, `docs/API_INVENTORY.md`, `docs/AUDIT_FINDINGS.md`, `docs/AUTOMATION_AUDIT.md`, `docs/DATABASE.md`, `docs/DATABASE_AUDIT.md`, `docs/MOCK_INTERVIEW_IMPLEMENTATION_PLAN.md`, `docs/OUTREACH_SCRAPE_OVERHAUL.md`, `docs/P0_LAUNCH_CHECKLIST.md`, `docs/PENDING_PARTIAL_WORK.md`, `docs/PRODUCTION_READINESS.md`, `docs/SAAS_ROADMAP.md`, `docs/SECURITY_CHECKLIST.md`, `docs/SECURITY_SIGNOFF_TEMPLATE.md`, `docs/SITE_AUDIT.md`, `docs/TESTING_REPORT.md`, `docs/WINDOWS_SETUP.md` (references obsolete `C:\xampp\htdocs\applyxainew`), `docs/install.md`, `docs/support.md`.
- **C2 — Feature & CLI Config Docs Holding Detail Partially Covered Elsewhere (`10` files — owner decision required: accept deletion vs. archive to `docs/archive/`):**
  - Legacy CLI-bot `config/*.py` user guides (`6` files): `docs/config-personals.md`, `docs/config-questions.md`, `docs/config-search.md`, `docs/config-secrets.md`, `docs/config-settings.md`, `docs/configuration.md` (field comments remain in `config/*.py`, but standalone markdown guides disappear if deleted).
  - Feature / packaging detail notes (`4` files): `docs/AGENT_WINDOWS.md` (`320`L — PyInstaller & Windows distribution), `docs/MOCK_INTERVIEW.md` (`47`L), `docs/MOCK_INTERVIEW_BEHAVIOR.md` (`19`L), `docs/INSTITUTE_OUTREACH.md` (`74`L — Firecrawl/WhatsApp/outreach flow). High-level behavior is audited in `deep_enterprise_audit/03, 04, 06`, while step-level feature details reside only in these files.

**Disposition status:** **0** restorations and **0** deletions executed yet; awaiting owner approval on `Group A (12) + Group B (5) + C1 (20) + C2 (10)`.

---

## 5. Git Reconciliation Plan & Dependency Proof (Waves A and Atomic Wave B+C)

### 5.1 AST Cross-Slice Import Proof (Why Slices 2–9 Form One Atomic Group)

Static AST analysis of all Python modules across Slices `2–9` confirmed bidirectional and hub cross-imports:
- `S2 <-> S3` (`catalogue_service`/`workspace`/`deps` <-> `tenant_context`)
- `S6 <-> S7` (`application_preparation_service` <-> `execution_orchestrator`)
- `S7 <-> S8` (`application_execution_service`/`execution_orchestrator` <-> `destination_adapters`/`destination_integration_service`)
- `S9 <-> S2..S7` (`backend/app/main.py`, `backend/app/models/__init__.py`, `backend/app/models/enums.py`, `backend/app/core/config.py`, `backend/app/api/admin.py`, `backend/app/api/deps.py`, `backend/app/worker.py`, `backend/app/services/admin_service.py`)
- Frontend wiring hubs (`frontend/src/App.tsx`, `AppShell.tsx`, `services/endpoints.ts`, `types.ts`) likewise import pages across Slices `2`, `3`, `6`, `7`, and `9`.
- Alembic migrations `20261107_0041` through `20261203_0052` form a single linear chain.

**Conclusion:** Individual Slices `2–9` **cannot** pass `pytest` or `tsc` at intermediate commits without fragile partial hunk splitting (`git add -p`). Therefore:

### 5.2 Exact Proposed Commit Plan (`311` Active Files incl. M17.1-R Deliverables)

1. **Pre-Commit Index Hygiene (`16` CRLF-noop files):** Refresh Git index / normalize EOL for the `16` tracked ` M` files having `0` content diff lines (`automation/sources/challenges.py`, `backend/app/models/candidate_referral.py`, `backend/app/services/career_ai_service.py`, `backend/app/services/professional_ai_service.py`, `backend/app/services/profile_ai_enhance_service.py`, `backend/tests/test_common_answers_ai_service.py`, `backend/tests/test_profile_ai_enhance_service.py`, `desktop/src/apiBackendStore.ts`, `desktop/src/autoUpdate.ts`, `frontend/e2e/smoke.spec.ts`, `frontend/src/components/DesktopServerStatus.tsx`, `frontend/src/lib/customQuestionsDedupe.ts`, `scripts/fetch_chromedriver.ps1`, `tests/test_challenges.py`, `tests/test_manual_login_retry.py`, `tests/test_naukri_apply_loop.py`).
2. **Wave A — Standalone Commits (Independently Validatable):**
   - **Commit A1 — `Slice 1` (`143` files):** Documentation & governance (`docs/BACKLOG.md`, `docs/README.md`, Master Plan, Traceability, `docs/monetization/*`, `docs/audit/*`, `docs/planning/PHASE17_IMPLEMENTATION_PLAN.md`, `docs/PHASE*.md`), plus approved Option B1 doc restorations/deletions.
   - **Commit A2 — `Slice 10` (`9` files):** Desktop packaging, upload scripts & root engine (`build/applyxai_agent_worker.spec`, `scripts/upload_agent.ps1`, `scripts/upload_desktop_chunks.ps1`, `scripts/upload_desktop_until_done.ps1`, `modules/open_chrome.py`, `runAiBot.py`, `automation/linkedin_cards.py`, `tests/test_driver_arch.py`, `tests/test_linkedin_cards.py`) — independently validated by `pytest tests`.
3. **Wave B+C — Atomic Platform & Test-Reliability Stack (`159` files across Slices `2–9 + 11`):**
   - **Recommended:** Commit `Slices 2–8` (`93` files: Alembic `0041`–`0052`, Monetization Ph1, Multi-Tenant Domains, Browser Foundation, Discovery, Preparations, Unified Execution, Destinations), `Slice 9` (`53` files: Staging Docker/Nginx/Startup/Core hubs & frontend hubs), and `Slice 11` (`13` files: `test_auth_api.py`, `playwright_runtime.py`, `playwright_worker.py`, `test_playwright_runtime.py`, `test_staging_container_config.py`, `domain_service.py`, `test_admin_domains.py`, and the `6` Phase 17.1/17.1-R/17.2 markdown deliverables) either as:
     - **Option 1 (Cleanest CI/bisect safety):** One atomic squash-free wave (`Wave B` feature slices committed only if tagged un-merged stack, followed immediately by `Wave C` wiring + M17.1 reliability) OR a single atomic `Wave B+C` commit so every commit on `socialapp` passes `pytest` + `tsc` + `vitest` cleanly.
     - **Option 2 (Per-feature review commits):** Stage `Slices 2–8 -> 9 -> 11` locally in order on an integration branch / stack, verify full suite at the tip, and preserve clean topic commits for review (note intermediate commits inside `Wave B` will not import-check alone).
4. **Explicitly Excluded From All Commits:** `.env`, `user_config.json`, `storage/applyxai.db`, `backend/storage/applyxai.db`, `logs/`, `dist/`, `venv/`, `22` scratch files, and the `4` active dev logs (`backend.log`, `backend.err.log`, `frontend/vite.log`, `frontend/vite.err.log`).

---

## 6. Scratch Cleanup Plan & `.gitignore` Proposal

- **Active Process Check:** `Get-Process` verified **no** `celery`, `electron`, `playwright`, or `applyxai` desktop process is accessing the `22` scratch artifacts (`backend.log`/`vite.log` belong to `:8010` PID `20436` and `:5173` PID `8252` and are excluded from deletion).
- **Verified Scratch Targets Pending Owner Deletion Approval (`22` files):**
  - `.tmp-asar-extract/` (`18` non-ignored files + `node_modules/`, timestamp `2026-12-03 14:16`)
  - `celerybeat-schedule.bak` (`95` B), `celerybeat-schedule.dat` (`4,120` B), `celerybeat-schedule.dir` (`95` B) (timestamp `2026-10-19 14:49`)
  - `frontend/test-results/.last-run.json` (`45` B, timestamp `2026-10-30 17:48`)
- **Recommended Narrowly Scoped `.gitignore` Rules (apply only with approval):**

```gitignore
# Local scratch, beat state, Playwright test artifacts & dev server logs
.tmp-asar-extract/
celerybeat-schedule.*
frontend/test-results/
playwright-report/
/backend.log
/backend.err.log
/frontend/vite.log
/frontend/vite.err.log
```

---

## 7. Domain Challenge Security Verification (`domain_service.py`)

### 7.1 Code Review & Hardening Applied

Reviewed `backend/app/services/domain_service.py::_current_challenge()` and `verify_domain()` against all six security invariants:

1. **Issue discovered during review:** The initial `status_rank` (`PENDING=0, CONSUMED=1, EXPIRED=2, REVOKED=3`) allowed an older `CONSUMED` challenge (`T1`) to shadow a newer `EXPIRED` challenge (`T2 > T1`) on repeat verification attempts. Additionally, calling `verify_domain()` when the active challenge was `REVOKED` overwrote `status` to `EXPIRED` instead of preserving the `REVOKED` audit state.
2. **Hardening implemented (`backend/app/services/domain_service.py`):**
   - `_current_challenge()` now prioritizes active `PENDING` (`0`) over all non-pending statuses (`1`), then orders strictly by `created_at.desc()`, `expires_at.desc()`, with non-revoked tiebreak (`CONSUMED=0, EXPIRED=1, REVOKED=2`) only when timestamps match identically.
   - `verify_domain()` now rejects `DomainChallengeStatus.REVOKED` with `409 CHALLENGE_REVOKED` while preserving `status = REVOKED` and logging `DomainEventType.VERIFICATION_FAILED`.
   - Verified cross-tenant/domain isolation: `_domain()` enforces `domain.institute_id == institute_id` (`404`), `_current_challenge()` filters by `domain_id == domain.id`, and `_txt_matches()` performs `hmac.compare_digest` on `hash_token(...)` scoped to `_applyxai-verification.<hostname>`.

### 7.2 New Security Regression Tests Added (`backend/tests/test_admin_domains.py`)

- `test_revoked_and_superseded_challenges_cannot_be_reused`: Confirms old TXT token fails after superseding (`VERIFICATION_FAILED`) and direct verification against a `REVOKED` challenge returns `409 CHALLENGE_REVOKED` without overwriting `REVOKED`.
- `test_expired_matching_challenge_rejected_and_newer_expired_beats_older_consumed`: Confirms a previously consumed challenge returns `CHALLENGE_CONSUMED` and a newer expired challenge (even with matching DNS TXT) fails with `CHALLENGE_EXPIRED` repeatedly without resurrecting the older consumed challenge.
- `test_domain_challenge_tenant_and_domain_isolation`: Confirms cross-institute challenge/verify returns `404` and Domain A's valid TXT record cannot verify Domain B.
- **Targeted domain & edge run:** `test_admin_domains.py` + `test_institute_domains.py` + `test_edge_infrastructure.py` → **63 passed, 0 failed** (`73.63s`).

---

## 8. Docker & WSL Readiness Assessment (Non-Destructive)

| Command | Observed Output | Exit Code | Status |
|---|---|---:|---|
| `docker --version` | `Docker version 29.10.1, build c48360f` | `0` | CLI Installed |
| `docker compose version` | `Docker Compose version v5.8.1` | `0` | Compose v5 Installed |
| `docker info` | `ERROR: Error response from daemon: Docker Desktop is unable to start` | `1` | **BLOCKER: Engine not running** |
| `wsl --status` | `Default Version: 2` — **`The WSL 2 kernel file is not found. To update or restore the kernel please run 'wsl --update'.`** | `-444` | **BLOCKER: Missing WSL2 kernel** |
| `wsl --list --verbose` | `Windows Subsystem for Linux has no installed distributions.` | `-1` | No WSL distro present |

- **Storage audit:** `C:\` has `~155.4 GB` free (`155,443,343,360` B); `D:\` has `~3.96 TB` free (`3,959,744,094,208` B). `%APPDATA%\Docker\settings-store.json` currently sets `"EngineTypeWindows": "wsl2"` with **no custom `D:` data directory configured** (default WSL disk would land on `C:`). Relocating Docker Desktop's virtual disk / WSL data path to `D:\Docker\data` is included as a mandatory M17.2 prerequisite before building containers.
- **Mandatory Compose validation executed (NOT skipped):** Because Docker CLI + Compose v2/v5 are installed, `REQUIRE_DOCKER_VALIDATION=1` ran `backend/tests/test_staging_container_config.py` → **18 passed, 0 skipped, 0 failed** (`1.27s`, exit `0`).

---

## 9. Final Regression Validation Results (Post-All-Edits)

| Suite | Exact Command | Exit Code | Duration | Passed | Failed | Errors | Skipped |
|---|---|---:|---:|---:|---:|---:|---:|
| **Backend** | `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | **0** | 377.16s | **749** | 0 | 0 | **6** |
| **Mandatory Docker Compose Check** | `$env:REQUIRE_DOCKER_VALIDATION="1"; .\venv\Scripts\python.exe -m pytest backend/tests/test_staging_container_config.py -v --tb=short` | **0** | 1.27s | **18** | 0 | 0 | 0 |
| **Root Engine & Agent** | `.\venv\Scripts\python.exe -m pytest tests -q --tb=line` | **0** | 64.99s | **394** | 0 | 0 | **1** |
| **Frontend Typecheck** | `npm run typecheck` (in `frontend/`) | **0** | 15.47s | pass | 0 | 0 | 0 |
| **Frontend Vitest** | `npm test` (in `frontend/`) | **0** | 70.94s | **166** (36 files) | 0 | 0 | 0 |
| **Desktop Typecheck** | `npx tsc --noEmit` (in `desktop/`) | **0** | 9.00s | pass | 0 | 0 | 0 |

### Environment-Gated Skips Reported Separately (7 Total)

1. `backend/tests/test_migrations.py:66` (`1`) — `TEST_POSTGRES_URL` not set.
2. `backend/tests/test_statement_timeout.py:23` (`1`) — `TEST_POSTGRES_URL` not set.
3. `backend/tests/test_playwright_runtime.py:54` (`4`) — Playwright Chromium executable absent locally.
4. `tests/test_ai_connections.py:150` (`1`) — `OPENAI_API_KEY` not set (live AI marker).

*(Note: `test_staging_container_config.py::test_rendered_compose_config_hides_secret_values_and_internal_ports` **ran and passed** using `docker compose config` — `0` Docker skips.)*

---

## 10. Remaining Blockers & M17.2 Prerequisites

1. **Owner Approvals Pending:** Option B1 doc disposition (`47` files), Waves A / B+C commit plan (`311` files + `16` CRLF-noop refresh), and scratch cleanup (`22` files + `.gitignore`).
2. **WSL2 Kernel & Docker Daemon Blocker:** Owner/admin must execute `wsl --update` (and enable Windows Update for Microsoft products if required), configure Docker Desktop storage location to `D:\Docker\data`, and verify `docker info` succeeds.
3. **M17.2 Isolated Infrastructure Execution:** Execute `docs/planning/PHASE17_2_INFRASTRUCTURE_EXECUTION_PLAN.md` (`applyxainew-dev` project, ports `5435` / `6380` / `8010` / `5173`, Chromium install, desktop launcher portability, and `desktop/package-lock.json` + `agent/VERSION.txt` alignment).
4. **Governance Boundaries Maintained:** `VERSION` remains `1.2.22`; Alembic remains `0052`; protected feature flags remain disabled by default; Monetization Phase 2 remains **NO-GO**; production deployment remains **unauthorized**.
