# Phase 15.1 — Production readiness closure audit

**Implementation status:** IMPLEMENTED AND VALIDATED

**Production readiness:** NOT PRODUCTION-READY

The full backend suite exits 0. Hosted HTTPS, hosted staging, ClamAV, a live Redis kill, and an external alert webhook were not available and stay blocked. Production was not deployed. No employer site was contacted. No employer application was submitted. Phase 16 was not started.

## 1. Executive summary

Phase 15 left the suite at 594 passed, 16 failed, 100 errors, exit 1. Those failures were three software defects, not 116 independent bugs. The settings cache split, the Celery publish into the developer Redis, and the non-atomic primary-domain update are fixed. PostgreSQL `statement_timeout` is set on connect. Alerts are recorded in process. The browser measurement now includes CPU time and cleanup.

## 2. Initial Phase 15 findings

`docs/PHASE15_1_INITIAL_CLOSURE_AUDIT.md` lists C15-01 through C15-11 from the Phase 15 log at `%TEMP%\applyxai-phase15-pytest.txt`.

## 3. Root cause of each full-suite failure

| Group | Cause |
| --- | --- |
| Empty mailbox, about 100 errors and the later assertion failures | `get_settings.cache_clear()` built a second Settings object. Auth kept the original, where `.env` has `REQUIRE_EMAIL_VERIFICATION=false`, so register sent no token. |
| `test_full_flow` and other interview failures | Redis on port 6379 accepted `.delay()`. The worker cannot see the test database, so completion stayed queued. |
| `test_concurrent_primary_changes_leave_one_primary` | Two flushes could leave zero primaries on SQLite. |
| `test_migrations.py` SQLite | Revision `0040` cannot alter a constraint on SQLite. The migration was not edited. The test now expects that `NotImplementedError`. |

## 4. Mailbox and email test fixes

The test setup patches verification and SMTP on every live Settings object and no longer clears the settings cache. `backend/tests/test_email_isolation.py` checks a captured token, an empty mailbox in the next test, one Settings object, the token link, and an SMTP send that swallows a refused connection. No message was sent to Gmail.

## 5. Mock interview feedback contract

`docs/PHASE15_1_MOCK_INTERVIEW_FEEDBACK_CONTRACT.md`. Tests set `MOCK_INTERVIEW_FEEDBACK_INLINE=true`. Development and production leave it false, publish to Celery, and return HTTP 202 without inventing feedback. The frontend already polls the job.

## 6. PostgreSQL statement timeout

`DATABASE_STATEMENT_TIMEOUT_MS=30000` on PostgreSQL connections. `0` disables it for maintenance. Disposable database `applyxai_phase151` on port 5433 cancelled `pg_sleep(2)` at 200 ms and the next `SELECT 1` succeeded after rollback. The database was dropped and the cluster was stopped. Port 5432 was not used. `storage/applyxai.db` stayed at Alembic `0052`.

## 7. Malware scanning

`127.0.0.1:3310` timed out. The scanner is not operational. Uploads are not given a fake clean result. Details are in `docs/PHASE15_1_MALWARE_SCANNING_VALIDATION.md`.

## 8. Worker failure injection

Live Redis was not stopped. It is the developer instance on port 6379. Broker rejection and the inline test path are covered. Existing lease, claim, and cancellation tests are in the green suite. Details are in `docs/PHASE15_1_WORKER_FAILURE_INJECTION.md`.

## 9. External alerting

`operational_alerts.py` dedupes for 60 seconds, stores attempts, and does not raise when delivery fails. `ALERT_WEBHOOK_URL` is empty, so external delivery is blocked. Health emits `database_unavailable` when `SELECT 1` fails.

## 10. Browser capacity

`docs/PHASE15_1_BROWSER_CAPACITY_CLOSURE.md`. Ten local contexts, peak working set 994,803,712 bytes, cleanup 180 ms, failures 0, storage isolated. Launch CPU time was 687 ms. A CPU percentage is not claimed. The default context limit remains 1. Windows did not enforce a memory cap.

## 11. HTTPS and Nginx status

**BLOCKED.** DNS and live Nginx were not changed. HSTS was not weakened.

## 12. Hosted staging status

**BLOCKED.** No staging host was provided. Local tests are not a staging deployment.

## 13. Runbook validation

`docs/PHASE15_1_RUNBOOK_VALIDATION.md`. Disposable Postgres start, migrate, compare, downgrade, timeout, drop, and stop ran. A public deploy, Nginx install, and live rollback did not run.

## 14. PostgreSQL migration status

With `TEST_POSTGRES_URL` pointed at `applyxai_phase151`, `test_upgrade_matches_models_then_downgrade_cleans_up` passed for PostgreSQL, including upgrade to `0052` and downgrade to base. The SQLite parameter passed by asserting the known `0040` `NotImplementedError`. JSON-to-JSON compare noise on `user_profiles` is ignored only when both sides are JSON. Revision `0040` was not edited.

## 15. Full regression results

| Suite | Command | Environment | Passed | Failed | Skipped | Exit | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Full backend | `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | SQLite | 720 | 0 | 2 | 0 | `%TEMP%\applyxai-phase151-pytest.txt` |
| PostgreSQL timeout and migrations | The same tests with `TEST_POSTGRES_URL` on `applyxai_phase151` | PostgreSQL 18, port 5433 | 3 | 0 | 0 | 0 | Command output. The two skips above are these tests when the URL is unset. |
| Primary-domain race | `pytest backend/tests/test_admin_domains.py::test_concurrent_primary_changes_leave_one_primary` eight times | SQLite | 8 | 0 | 0 | 0 | Each run printed one pass |

The two full-suite skips are explicit: PostgreSQL migration and statement-timeout tests wait for `TEST_POSTGRES_URL`. They passed when that URL pointed at the disposable database.

## 16. Frontend results

| Command | Passed | Failed | Skipped | Exit |
| --- | --- | --- | --- | --- |
| `npm run typecheck` | completed | 0 | 0 | 0 |
| `npm run build` | completed | 0 | 0 | 0 |

Vite built in 1.83s and reported the existing chunk-size warning. The build does not prove a browser workflow.

## 17. Feature flag values

Code defaults. `.env` does not set them.

| Flag | State |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |
| `PLAYWRIGHT_RUNTIME_ENABLED` | false |
| `PLAYWRIGHT_SCREENSHOTS_ENABLED` | false |
| `DESTINATION_INTEGRATIONS_ENABLED` | false |
| `MOCK_INTERVIEW_FEEDBACK_INLINE` | false in the application, true only inside tests |
| `live_submission_enabled` | false |

## 18. Remaining production blockers

- No production host was started.
- Live HTTPS, Nginx, and DNS are blocked.
- Hosted staging is blocked.
- ClamAV is not installed.
- External alert delivery has no webhook.
- The developer Redis was not killed, so a live worker interruption was not induced.
- `TENANT_ENFORCEMENT` stays false.
- Statement timeout is 30 seconds in application connections and is not a capacity or backup SLA.

## 19. Residual security risks

A lost encryption key still cannot decrypt old ciphertext. HSTS in the prepared Nginx file includes subdomains and must wait until every covered hostname serves HTTPS. The in-process alert list disappears when the process stops. Unscanned uploads remain possible while ClamAV is absent, and a configured but unreachable scanner still rejects the upload.

## 20. Final recommendation

Accept Phase 15.1 as implemented and validated for the software closure. Do not treat the service as ready for production. Do not enable the protected flags, do not contact employer sites, and do not start Phase 16 until this report is reviewed.
