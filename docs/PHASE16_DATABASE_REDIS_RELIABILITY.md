# Phase 16 — PostgreSQL and Redis reliability

## PostgreSQL — locally validated on disposable port 5433

PostgreSQL 18. The cluster data directory is `%TEMP%\applyxai-phase103-pg`. Port 5432 was not used. The cluster was stopped afterward. `storage/applyxai.db` remained at Alembic `0052`.

| Check | Result |
| --- | --- |
| `pg_dump` of `applyxai_phase103` restored into `applyxai_phase16_restore` | Counts matched: 14 users, 11 jobs, 1 `Keep me`, revision `0052`. Restore database and dump removed. |
| `statement_timeout` of 200 ms | `pg_sleep(2)` raised `OperationalError`. The next `SELECT 1` succeeded after rollback. |
| Pool | `pool_pre_ping` is on. Pool size is the SQLAlchemy default. No explicit overflow or recycle was added. |
| Slow-query log | Not configured on this cluster. |

There is no scheduled backup. A successful dump is not a backup system. See `docs/PHASE16_BACKUP_RESTORE_VALIDATION.md`.

## Redis and Celery — blocked for destructive tests

`127.0.0.1:6379` answered a TCP connect. That is the developer broker. It was not flushed, stopped, or replaced. An isolated staging Redis was not provided, so broker-outage and worker-kill tests were not run against it.

Celery remains one app in `backend/app/worker.py`. Discovery and browser recovery stay idle while `JOB_DISCOVERY_ENABLED` and `BROWSER_WORKERS_ENABLED` are false. No second queue was added. Duplicate execution protection stays in the existing conditional claim and the orchestrator.
