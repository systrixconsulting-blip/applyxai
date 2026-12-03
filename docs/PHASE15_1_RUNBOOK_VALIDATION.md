# Phase 15.1 — Runbook validation

No production host was used. The development SQLite database stayed at Alembic `0052`.

| Step | Result |
| --- | --- |
| Start disposable PostgreSQL 18 on port 5433 | Executed. Log file outside the data directory. |
| Create database `applyxai_phase151` | Executed. |
| Alembic upgrade to head, model comparison, downgrade to base | Executed on `applyxai_phase151`. Exit 0. |
| Statement timeout and rollback | Executed on that database. |
| Dump and restore | Executed in Phase 15 on `applyxai_phase103`. Not repeated against the user's database. |
| Drop `applyxai_phase151` and stop the cluster | Executed. |
| API process on a public host | Not executable. |
| Celery on a public host | Not executable. |
| Nginx and TLS install | Not executable. Blocked. |
| Worker drain on a live host | Not executable. The flags stay false, so workers are not claiming. |
| Rollback of a live deployment | Not executable. Disposable downgrade of `0052` to `0051` was proven in Phase 15 and was not repeated on `storage/applyxai.db`. |

Startup fails closed only when `APP_ENV=production` and a required check is missing. That path was covered by `test_production_readiness.py` without starting a production server.
