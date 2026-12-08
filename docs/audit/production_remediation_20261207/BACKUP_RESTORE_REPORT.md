# Backup / Restore Report — 2026-12-07 (lab)

| Step | Result |
|------|--------|
| Source | Disposable `applyxainew_test` only |
| Tool | `pg_dump` inside `applyxainew-dev-postgres` |
| Restore target | `applyxainew_r2_restore` (created then dropped) |
| Integrity checked | Schema migrates; **`alembic_version = 0074`** after restore |
| Row-level business data audit | **Not** a full checksum of candidate/resume payloads — revision presence ≠ complete data-integrity certification |
| Secrets | Not logged |

Evidence: `evidence/r2_postgres_ops_cert.txt`

## Lab success vs production operations

| Lab disposable test | Production backup schedule (still required) |
| --- | --- |
| One-off dump/restore on disposable DBs | Scheduled backups, retention, off-site copy |
| Confirms tooling + migration head survive restore | Confirms RPO/RTO with periodic restore drills on staging |
| Safe to destroy after test | Monitored alerts, access control, encryption at rest |

This report **does not** certify an operational production backup program.
