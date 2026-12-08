# PostgreSQL Migration Report — R2/R3 — 2026-12-07

## Matrix

| Check | Result |
|-------|--------|
| Fresh upgrade base → 0074 | **PASS** |
| Downgrade 0074 → base | **PASS** (0074 downgrade bind-param repair retained) |
| Re-upgrade to head | **PASS** |
| pytest `test_migrations[postgresql]` + safety | **PASS** (reconfirmed in R2) |
| Concurrent advisory locks | **PASS** |
| Connection recovery | **PASS** |
| Transaction rollback smoke | **PASS** |

## Backup / restore

| Check | Result |
|-------|--------|
| `pg_dump` of `applyxainew_test` | **PASS** |
| Restore into `applyxainew_r2_restore` | **PASS** |
| Restored `alembic_version` | **0074** |
| Cleanup restore DB | **PASS** |

Destructive ops were limited to disposable `applyxainew_test` / `applyxainew_r2_restore` only.

Evidence: `evidence/r2_postgres_ops_cert.txt`, `evidence/r2_r0r1_reconfirm_*.xml`
