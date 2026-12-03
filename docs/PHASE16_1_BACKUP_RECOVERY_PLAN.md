# Phase 16.1 — Backup and recovery plan

**No schedule is configured.** The manual command remains `scripts/backup_postgres.sh`.

| Data | Method | Frequency | Retention | Encryption | Isolation |
| --- | --- | --- | --- | --- | --- |
| PostgreSQL | `pg_dump -Fc` to backup storage | Daily once a host exists. Not running now. | 7 daily, 4 weekly. Not enforced. | Encrypt the dump with a tool whose key is not stored next to the dump. Not configured. | Different volume from the database |
| Uploaded files | Copy `staging-storage` | Same day as the database dump | Same | Same key rule | Different volume |
| Fernet material | Secrets manager export of `SECRET_KEY`, `JWT_SECRET`, and `FERNET_PREVIOUS_SECRETS` | On every rotation | Keep the previous secret until re-encryption finishes | The secrets manager | Not inside the database dump |

Restore: create an empty database, `pg_restore`, confirm `alembic_version`, then copy files, then start the API with the restored keys. Phase 16 showed a disposable restore at revision `0052`. That was not this development database.

RPO and RTO are undefined until the daily job exists and a timed restore is recorded. An operator with database access owns the restore. This phase did not grant that access.

A missed dump is an interrupted backup. The next successful dump is the new point. There is no continuous WAL archive.
