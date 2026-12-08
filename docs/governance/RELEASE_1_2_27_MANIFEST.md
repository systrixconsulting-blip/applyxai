# ApplyX AI 1.2.27 — final local release manifest

**Date:** 2026-12-08  
**Branch:** `socialapp`  
**VERSION:** `1.2.27` (no bump)  
**Alembic head:** `0074`  
**Parent HEAD before freeze:** `0db18ad722ce5f3d5caa1d1aeab405b7f2294911`  
**Freeze commit:** `df855b2db4f288c1e7dc0bdbb07db499ec87b785`  
**Remote push:** **NOT AUTHORIZED** (MP-S5 D6 deferred)

## Scope of this freeze commit

Safety-validation delta + product version authority alignment:

- Payment vs career-automation containment clarification (`ALLOW_LIVE_EXTERNAL_ACTIONS` independent of monetization)
- Production null-payment policy when monetization flags are off
- Governance docs / owner packet / PSP checklist / release scope alignment
- `APP_VERSION` defaults from repo-root `VERSION` (was hardcoded / `.env`-overridden `0.1.0`)
- Regression tests for version authority and external-action containment

Excluded from freeze: `docs/mp-s5/**` (workforce design — lands on `feature/mp-s5-workforce-1.3.0`), secrets, `.env`, regenerated binary screenshots.

## Certification evidence (local)

| Suite | Result | Evidence |
| --- | --- | --- |
| Version + PG migration + Redis isolation focused | PASS | `docs/mp-s5/evidence/baseline_version_migration_redis.txt` |
| Containment / isolation / settings / checkout | 34 passed | `docs/mp-s5/evidence/freeze_r0_containment*` |
| Full backend (first run) | 1087 / **1 flake** (`test_staff_run_queues_playwright_for_live_destination` lease race) | `freeze_backend_full*` |
| Full backend (certifying retry) | **1087 / 0 / 0 / 0** | `freeze_backend_full_retry*` |
| Frontend Vitest | **244 / 244** | `freeze_frontend_vitest.txt` |
| TypeScript `tsc --noEmit` | PASS | `freeze_frontend_tsc.txt` |
| Frontend production build | PASS | `freeze_frontend_build.txt` |
| Playwright browser pack | **15 passed / 1 skipped** | `freeze_browser_e2e.txt` |
| Disposable PG migration base↔0074 | PASS | migration tests in backend suite + baseline findings |
| Redis auth on `:6380` | PASS (PING with auth) | `BASELINE_DB_REDIS_FINDINGS.md` |

## Safety posture (unchanged fail-closed)

| Control | State |
| --- | --- |
| Monetization catalogue / checkout v2 | OFF |
| `ALLOW_LIVE_EXTERNAL_ACTIONS` | OFF |
| `JOB_SIGNUP_AUTOMATION_ENABLED` | OFF |
| Destination / Playwright live | OFF |
| Hosted deploy / remote push | NOT AUTHORIZED |

## Infrastructure notes

- Isolated PG `127.0.0.1:5435` / Redis `127.0.0.1:6380` used for cert.
- `applyxainew_dev` volume remains **empty** (not stamped).
- Migration cert used disposable `applyxainew_test` only.
- ApplyX AI Pro infrastructure not used.

## Post-freeze

1. Create `feature/mp-s5-workforce-1.3.0` from this freeze commit.  
2. All MP-S5 workforce implementation occurs on that branch only.  
3. Do not modify this frozen release for workforce work.
