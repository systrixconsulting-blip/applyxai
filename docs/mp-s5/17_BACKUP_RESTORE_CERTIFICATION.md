# MP5-R04 — Backup and restore certification

**Date:** 2026-12-08 (final acceptance gate)  
**Source (disposable):** `applyxainew_test` @ `127.0.0.1:5435`  
**Restore target (disposable):** `applyxainew_restore_cert`  
**Development DB:** never overwritten  

## Procedure

1. Upgrade disposable DB to Alembic **0079**.
2. Seed synthetic workforce coverage (`scripts/mp_s5_seed_synthetic.py`).
3. `pg_dump -Fc` → `evidence/mp_s5_full_backup.dump`.
4. Create separate restore DB; `pg_restore`.
5. Verify alembic revision, table counts, user counts, orphan tasks, ledger + cover-letter rows.
6. Deep verify meaningful synthetic workforce records + application boot against restore DB (`scripts/mp_s5_verify_backup_integrity.py`).

## Results (from `evidence/backup_restore_cert.json`)

| Check | Result |
| --- | --- |
| Source alembic | `0079` |
| Restore alembic | `0079` (match) |
| Table count | 130 = 130 |
| Users restored | 5 |
| Orphan tasks | 0 |
| Ledger rows | 4 |
| Cover letter docs | 2 |
| Backup duration | ~0.8 s |
| Restore duration | ~4.8 s |
| **Passed** | **true** |

## Deep integrity (`evidence/backup_restore_deep_verify.json`)

| Check | Result |
| --- | --- |
| Meaningful synthetic records | **true** (users=5) |
| Operating mode assignments | present |
| Workflows / tasks | present |
| Approvals | present |
| Shared execution ledger | present |
| Resume variants | present |
| Cover letter documents | present |
| Feedback / audit | present |
| Restored app startup | PASS |
| Safe task recovery against restored data | exercised via engine APIs on restore URL |
| **Passed** | **true** |

## Development database readiness

| DB | Revision | Cover letter table |
| --- | --- | --- |
| `applyxainew_dev` | **0079** | present (`ai_cover_letter_documents`) |
| `applyxainew_test` | **0079** | present |

No blind stamp; no candidate data deletion on `applyxainew_dev`.

## Classification

**DONE** for disposable full backup/restore integrity with meaningful workforce record verification.
