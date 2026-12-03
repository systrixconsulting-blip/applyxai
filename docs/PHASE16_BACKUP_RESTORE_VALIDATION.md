# Phase 16 — Backup and restore

**A scheduled backup system does not exist.** `scripts/backup_postgres.sh` is a manual `pg_dump` template. Nothing in this workspace runs it on a timer. There is no retention job and no encrypted off-site copy.

## What was executed

Disposable PostgreSQL on port 5433:

- `pg_dump -Fc` of `applyxai_phase103`.
- Restore into `applyxai_phase16_restore`.
- Both databases reported 14 users, 11 jobs, 1 job titled `Keep me`, Alembic `0052`.
- The restore database and the dump file were removed.
- The cluster was stopped.

Phase 15 also restored one disposable credential ciphertext and a 64-byte disposable file. Those bytes were not user documents. This phase did not repeat the ciphertext insert. User files in `storage/` were not copied.

## Targets, not measured SLAs

| Item | State |
| --- | --- |
| Frequency | Not scheduled. |
| Retention | Not configured. |
| Encryption of backup files | Not configured. The dump format is not an application encryption feature. |
| Storage isolation | The dump lived in the temp directory and was deleted. |
| RPO | Undefined until a schedule exists. |
| RTO | Not timed on a host. |
| Responsibility | An operator with database access. This phase did not grant that access. |

Development SQLite was not dumped, restored, or downgraded.
