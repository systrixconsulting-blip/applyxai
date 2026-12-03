# Phase 16.1 — Local validation

Containers were not started. The development database was not migrated. The developer Redis on port 6379 was not used.

| Command | Result | Exit |
| --- | --- | --- |
| `docker version` | Client 29.9.2. Engine pipe `dockerDesktopLinuxEngine` is absent. | 1 |
| `docker compose --env-file <temp placeholders> -f docker-compose.staging.yml config --quiet` | Rendered. Postgres, Redis, API, worker, and ClamAV have no host ports. Nginx publishes `127.0.0.1:8088` only. No service is privileged. | 0 |
| `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | 721 passed, 2 skipped. Skips are the PostgreSQL migration and statement-timeout tests, because `TEST_POSTGRES_URL` was unset. Collected total is 723. | 0 |
| Same interpreter, `backend/tests/test_migrations.py` and `backend/tests/test_statement_timeout.py`, `TEST_POSTGRES_URL` pointed at a new database `applyxai_phase161` on `127.0.0.1:5433` | 4 passed. The database was created for this run and dropped afterward. `applyxai_phase103` was not the target. | 0 |
| `npm run typecheck` then `npm run build` in `frontend` | Typecheck passed. Vite built in 1.81s. Chunk-size warning only. | 0 |
| SQLite `alembic_version` | `0052` after the suite. | 0 |
| Disposable cluster | Started for the four PostgreSQL tests, then stopped. | 0 |

Alert, encryption, and production-readiness tests are inside the 721. They include `test_operational_alerts.py` (3), `test_production_readiness.py` (4), and `test_security.py` (9).

Protected flags read from the process settings after the suite: job discovery, browser workers, tenant enforcement, Playwright runtime, Playwright screenshots, and destination integrations are all false. `APP_ENV` is development.
