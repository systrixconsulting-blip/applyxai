# Phase 15 — Enterprise production readiness audit

**Implementation status:** PARTIALLY IMPLEMENTED

**Production readiness:** NOT PRODUCTION-READY

Production was not deployed. No employer site was contacted. No employer application was submitted. LinkedIn and Naukri stayed rejected and blocked. The six protected flags stayed false. Phase 16 was not started.

## 1. Executive summary

Phase 15 added fail-closed production configuration, a non-secret admin diagnostic, and a Fernet previous-key decrypt path. Disposable PostgreSQL 18 on port 5433 upgraded from an empty database through revision `0052`, downgraded and upgraded again, and restored from `pg_dump` with matching counts. A ten-context browser measurement was recorded on a local mock page. Hosted HTTPS, hosted staging, malware scanning, and an external alert drain were not available and are recorded as blocked.

## 2. Initial architecture audit

`docs/PHASE15_INFRASTRUCTURE_BASELINE_AUDIT.md` was written before the code changes. The development database is SQLite at Alembic `0052`. Historical migration `0040` still cannot alter constraints on SQLite and was not edited.

## 3. Changes implemented

- Production settings reject wildcard CORS, a missing or memory Redis URL, and `DATABASE_ECHO`.
- `assert_production_runtime()` runs `SELECT 1` only when `APP_ENV=production` and refuses startup when the database, Redis, or encryption secret is not usable.
- `GET /api/admin/operations/diagnostics` returns booleans and flag states for a platform administrator.
- `FERNET_PREVIOUS_SECRETS` decrypts older ciphertext. The development key was not rotated.
- Revision `0052` drops its review index only when that index name is present, so a model-created schema can downgrade.
- The Phase 2 domain test stamps revision `0042` and upgrades back to `0042`. It no longer walks later downgrades on a `create_all` database.

## 4. Files created and modified

Created:

- `backend/app/core/startup_validation.py`
- `backend/tests/test_production_readiness.py`
- `docs/PHASE15_INFRASTRUCTURE_BASELINE_AUDIT.md`
- `docs/PHASE15_ENVIRONMENT_CONFIGURATION.md`
- `docs/PHASE15_POSTGRESQL_VALIDATION.md`
- `docs/PHASE15_SECRETS_AND_ENCRYPTION.md`
- `docs/PHASE15_HTTPS_NGINX_DEPLOYMENT.md`
- `docs/PHASE15_WORKER_RELIABILITY.md`
- `docs/PHASE15_BROWSER_CAPACITY_VALIDATION.md`
- `docs/PHASE15_AUTHORIZATION_SECURITY_VALIDATION.md`
- `docs/PHASE15_FILE_STORAGE_SECURITY.md`
- `docs/PHASE15_BACKUP_DISASTER_RECOVERY.md`
- `docs/PHASE15_MONITORING_ALERTING.md`
- `docs/PHASE15_SECURITY_REVIEW.md`
- `docs/PHASE15_STAGING_VALIDATION.md`
- `docs/PHASE15_DEPLOYMENT_RUNBOOK.md`
- `docs/PHASE15_ROLLBACK_INCIDENT_RUNBOOK.md`
- `docs/PHASE15_ENTERPRISE_PRODUCTION_READINESS_AUDIT.md`

Modified:

- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/app/api/admin.py`
- `backend/app/services/platform_settings_service.py`
- `backend/alembic/versions/20261203_0052_destination_permissions.py`
- `backend/tests/test_institute_domains.py`

## 5. Database migration results

| Check | Result |
| --- | --- |
| Empty database `applyxai_phase15_clean` on port 5433, `0001` through `0052` | Succeeded, including `0040`. Database dropped. |
| `applyxai_phase103` `0052` to `0051` to `0052`, including the edited downgrade | Succeeded. 11 jobs, 1 `Keep me`, 4 events. |
| Development `storage/applyxai.db` | Left at `0052`. Not downgraded. |
| SQLite replay of `0040` | Failed with `NotImplementedError` for constraint ALTER. Expected and unchanged. |

## 6. PostgreSQL validation

Port 5432 was not used. The disposable cluster was stopped at the end. Two concurrent conditional claims returned row counts 1 and 0. There is still no statement timeout in the engine.

## 7. Security validation

`docs/PHASE15_SECURITY_REVIEW.md` records eight findings. Live TLS (P15-02) and malware scanning (P15-03) remain open. The focused test command below passed.

## 8. Worker reliability

No new queue. Browser and discovery tasks stay idle while their flags are false. Expired-lease, single-winner claim, cancellation, and revocation tests are in the focused suite, which passed. A live Redis or database interruption against a running worker was not induced.

## 9. Browser capacity

Measured in one process with the context limit raised to 10. Defaults in configuration remain 1.

| Point | Time | Working set |
| --- | --- | --- |
| Launch | 505 ms | 282,886,144 bytes |
| 1 context | +99 ms | 368,136,192 bytes |
| 2 contexts | +66 ms | 438,845,440 bytes |
| 5 contexts | +207 ms | 656,240,640 bytes |
| 10 contexts | +387 ms | 1,021,272,064 bytes |

Failures: 0. Local storage, session storage, and cookies were isolated. CPU was not sampled. Windows did not enforce a memory cap. Ten contexts is a measurement, not a production target. Chromium 159.0.8154.6, Playwright 1.65.3. Destination `http://127.0.0.1:8765/`.

## 10. Tenant isolation

`TENANT_ENFORCEMENT` remains false. `test_tenant_enforcement.py` and `test_isolation.py` passed inside the focused suite.

## 11. File storage

Resume download stays behind the authenticated owner lookup. `test_resumes_api.py` and `test_resume_malware_scan.py` passed in the focused suite. `malware_scanning_operational` is false. A 64-byte disposable file restored with a matching SHA-256. User files in `storage/` were not copied.

## 12. Backup and restore

`pg_dump` of `applyxai_phase103` restored into `applyxai_phase15_restore` with equal counts: 14 users, 11 jobs, 1 `Keep me`, 2 execution requests, 4 events, 3 destinations, revision `0052`. A disposable credential ciphertext of length 120 matched after a second restore and did not contain the plaintext marker. The row, restore database, and dump were removed. Credential count returned to 0. This does not prove a production backup schedule.

## 13. Monitoring

`/api/health` and `/api/admin/operations/diagnostics` are the signals that exist. Simulated confirmations stay separate from employer-confirmed submissions. Certificate expiry, disk, queue depth, and backup alerts are not connected to an external system.

## 14. Staging test results

**BLOCKED.** No staging host, domain, or separate Redis was provided. The synthetic workflow was not executed on a staging site. Disposable PostgreSQL was used only for migration and restore.

## 15. Frontend validation

| Command | Environment | Passed | Failed | Skipped | Exit | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| `npm run typecheck` | frontend, `tsc -b --noEmit` | typecheck completed | 0 | 0 | 0 | Command output |
| `npm run build` | frontend production | build completed | 0 | 0 | 0 | Vite built in 2.14s. Chunk-size warning only. |

## 16. Full regression results

| Suite | Command | Environment | Passed | Failed | Skipped | Exit | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Production config and encryption | `.\venv\Scripts\python.exe -m pytest backend/tests/test_production_readiness.py -q --tb=short` | SQLite settings plus in-memory checks | 4 | 0 | 0 | 0 | Four passing tests |
| Focused worker, tenant, file, destination | `pytest` of `test_production_readiness.py`, `test_tenant_enforcement.py`, `test_isolation.py`, `test_browser_executions.py`, `test_playwright_runtime.py`, `test_application_execution.py`, `test_execution_cancellation.py`, `test_destination_integration.py`, `test_resumes_api.py`, `test_resume_malware_scan.py` | SQLite | 80 | 0 | 0 | 0 | Progress marks, 80 dots |
| PostgreSQL migrations | `alembic upgrade head` on `applyxai_phase15_clean`; downgrade/upgrade on `applyxai_phase103` | PostgreSQL 18, port 5433 | clean upgrade and both round trips | 0 | 0 | 0 | Alembic logs in this audit |
| SQLite migration replay | `pytest backend/tests/test_migrations.py::test_upgrade_matches_models_then_downgrade_cleans_up -q --tb=short` | SQLite | 0 | 1 | 1 | 1 | Fails in `0040` with `NotImplementedError`. Postgres parameter skipped because `TEST_POSTGRES_URL` is unset. |
| Concurrent claim | Disposable SQL conditional update, two sessions | PostgreSQL 5433 | 1 winner, 1 loser | 0 | 0 | 0 | Row counts `[1, 0]`, jobs 11 |
| Browser capacity | Process-local script, limit 10 | Local mock on `127.0.0.1:8765` | 10 contexts | 0 | 0 | 0 | Figures in section 9 |
| Credential restore | `pg_dump` / `pg_restore` of one ciphertext row | PostgreSQL 5433 | ciphertext matched | 0 | 0 | 0 | Length 120, plaintext absent |
| Full backend | `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=no` | SQLite | 594 | 16 | 1 | 1 | `%TEMP%\applyxai-phase15-pytest.txt`. Progress bar also shows 100 errors. |

The 16 failures and 100 errors are reported, not treated as passes. Several of those tests pass when run alone, including platform-settings and resume cases. In the full run, later setup fails with `no token email` because the captured outbox is empty. `test_mock_interviews_api.py::test_full_flow` also fails alone: session completion returns a queued feedback job, and the test expects inline feedback. That behavior was not changed in this phase. `test_migrations.py` fails on the known SQLite `0040` limitation.

## 17. Feature flag states

These values are the code defaults. `.env` does not set them.

| Flag | State |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |
| `PLAYWRIGHT_RUNTIME_ENABLED` | false |
| `PLAYWRIGHT_SCREENSHOTS_ENABLED` | false |
| `DESTINATION_INTEGRATIONS_ENABLED` | false |
| `live_submission_enabled` in the diagnostic | false |

## 18. Production blockers

- No authorized production host was started.
- Live DNS, Nginx, and certificates were not validated. **BLOCKED.**
- Hosted staging was not provided. **BLOCKED.**
- ClamAV is not operational.
- No statement timeout.
- No external alert drain for certificates, backups, queue depth, or disk.
- Full backend suite exits 1.
- `TENANT_ENFORCEMENT` remains off by decision for this phase.

## 19. Residual risks

A lost encryption key cannot decrypt existing ciphertext. HSTS in the prepared Nginx file includes subdomains and must be installed only when every covered hostname serves HTTPS. The ten-context measurement is not a capacity commitment. The full-suite email and mock-interview failures need a separate investigation before a production review.

## 20. Deployment readiness

The runbook is `docs/PHASE15_DEPLOYMENT_RUNBOOK.md`. It was not executed. Deployment is not authorized.

## 21. Rollback readiness

The runbook is `docs/PHASE15_ROLLBACK_INCIDENT_RUNBOOK.md`. Disposable PostgreSQL downgrade of `0052` to `0051` and the return to `0052` succeeded. The development SQLite database was not downgraded.

## 22. Final recommendation

Accept Phase 15 as a foundation that is only partly implemented. Do not treat the service as ready for production. The next review should supply a staging host and certificate access, or explicitly keep those items blocked. Do not enable the protected flags, do not contact employer sites, and do not start Phase 16 until this report is accepted.
