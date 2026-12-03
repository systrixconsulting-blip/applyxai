# Phase 15 — PostgreSQL validation

PostgreSQL 18 on disposable port **5433** only. The data directory is `%TEMP%\applyxai-phase103-pg`. Port 5432 and `storage/applyxai.db` were not modified. The development SQLite database stayed at Alembic `0052` and was not downgraded. Historical migration `0040` was not edited. SQLite still cannot replay that revision's constraint alteration; PostgreSQL can.

The cluster was started with the log file outside the data directory. Empty `pg_logical` and `pg_notify` directories were created when they were missing. The cluster was stopped after the checks.

## Migration results

| Check | Result |
| --- | --- |
| Clean database `applyxai_phase15_clean` upgraded from empty to `0052` | Succeeded, including `0040` through `0052`. Database then dropped. |
| Existing disposable database `applyxai_phase103` downgraded `0052` to `0051` and upgraded again | Succeeded. Repeated after the downgrade was changed to drop `ix_destination_reviews_destination` only when that name exists. Jobs stayed 11, `Keep me` stayed 1, events stayed 4, revision returned to `0052`. |
| Counts after re-upgrade | 14 users, 11 jobs, 1 job titled `Keep me`, 2 execution requests, 4 execution events, 3 destinations, 0 credential rows, revision `0052`. |

## Concurrency

Two sessions issued the same conditional update from `queued` to `claimed` on one disposable row. Results were row counts `1` and `0`. The temporary row was deleted and the borrowed source row was restored to its previous status. Job count stayed 11.

This is the same conditional-update pattern used by the execution claim. It does not submit an application.

## Limits that remain

SQLAlchemy uses `pool_pre_ping`. There is no statement timeout and no idle-in-transaction timeout in the application engine. Those are production requirements and were not added as a silent behavior change. Unique indexes from Phases 11–14 remain the protection against a second active execution for one preparation.
