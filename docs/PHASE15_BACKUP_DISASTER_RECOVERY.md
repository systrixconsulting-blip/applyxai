# Phase 15 — Backup and disaster recovery

Restore was executed on disposable PostgreSQL port 5433. The development SQLite file and port 5432 were not used.

## What was restored

1. `pg_dump -Fc` of `applyxai_phase103` restored into `applyxai_phase15_restore`.
2. Counts matched the source: 14 users, 11 jobs, 1 `Keep me` job, 2 execution requests, 4 execution events, 3 destinations, revision `0052`. Credential rows were 0 at that point.
3. A disposable credential row was inserted with Fernet ciphertext of a test marker. A second dump restored into a new database. The restored ciphertext equalled the source ciphertext, length 120, and the plaintext marker was not present in the ciphertext. The source row was deleted. Leftover credential count returned to 0. The restore database and dump file were removed.
4. A 64-byte disposable file restored with an identical SHA-256. It was not a user document.

## What this does not prove

- User resume bytes in the development `storage/` directory were not dumped or restored.
- Encryption-key backup was not performed. The development key was not copied into the audit.
- No production backup schedule exists yet.

## Targets for an operator, not measured as production SLAs

| Item | Operator target until a hosted restore drill says otherwise |
| --- | --- |
| RPO | One daily logical dump plus continuous WAL archiving once a production cluster exists. Not configured here. |
| RTO | Restore the dump into a new database, restore the key from the secrets manager, then restore private files. Not timed on a production host. |
| Retention | Keep at least 7 daily dumps and one monthly dump. Not scheduled here. |

A dump command without the restore comparison above would not have been treated as success. The comparison succeeded for the disposable database and the disposable ciphertext row.
