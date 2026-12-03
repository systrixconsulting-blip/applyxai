# Phase 16 — Security and regression audit

| Suite | Command | Environment | Passed | Failed | Skipped | Exit | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Full backend | `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | SQLite | 721 | 0 | 2 | 0 | `%TEMP%\applyxai-phase16-pytest.txt` |
| Frontend typecheck | `npm run typecheck` | frontend | completed | 0 | 0 | 0 | `tsc -b --noEmit` |
| Frontend build | `npm run build` | frontend | completed | 0 | 0 | 0 | Vite built in 2.12s. Chunk-size warning only. |

Phase 15.1 was 720 passed, 0 failed, 2 skipped. This run is 721 passed. The added test is the local alert receiver. The same two skips remain: PostgreSQL migration and statement-timeout tests unless `TEST_POSTGRES_URL` is set. Both passed earlier on disposable port 5433.

No test was removed or weakened to reach exit 0. Dependency advisory scanning against an external feed was not run.

## Secret and configuration review

Runtime values read from the process, without printing secrets:

| Name | Value |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |
| `PLAYWRIGHT_RUNTIME_ENABLED` | false |
| `PLAYWRIGHT_SCREENSHOTS_ENABLED` | false |
| `DESTINATION_INTEGRATIONS_ENABLED` | false |
| `MOCK_INTERVIEW_FEEDBACK_INLINE` | false |
| `ALERT_WEBHOOK_URL` | empty |
| `CLAMAV_HOST` | empty |

`docker-compose.yml` still contains development passwords and publishes ports 5432 and 6379. It was not started. That file is a risk if someone runs it on this workstation.

Alert records and the admin diagnostic do not include the secret key. Resume scanning is not operational.
