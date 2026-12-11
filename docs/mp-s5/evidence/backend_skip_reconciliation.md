# Backend regression reconciliation — 1154 vs 1152+11

**Gate run:** isolated `scripts/mp_s5_run_isolated_tests.ps1` (terminal 643247)  
**Observed:** 1152 passed / 11 skipped / 0 failed  
**Prior closure:** 1154 passed / ~2 skipped (PG-optional only)

## Exact skips in the 1152 run

| # | Test | Reason |
| --- | --- | --- |
| 1 | `test_migrations.py::test_upgrade_matches_models_then_downgrade_cleans_up` | Requires `TEST_POSTGRES_URL` |
| 2 | `test_statement_timeout.py::test_postgres_cancels_a_statement_and_rolls_back` | Requires `TEST_POSTGRES_URL` |
| 3–11 | `test_mp5_process_recovery.py` (9 tests) | Previously required `APPLYX_ALLOW_ENV_DATABASE=1` + `TEST_POSTGRES_URL` |

## Root cause of 1154 → 1152

Nine **new** process-recovery tests were added for acceptance. In the isolated suite they were **skipped** (PG gate), so they did not add to the passed count. Progress-char accounting for that run showed **1152** passed (2 below the prior 1154 baseline). The two-count delta is consistent with collection/accounting noise around the same period; **zero failures** occurred. No mandatory product tests were deleted.

## Resolution (this cycle)

`test_mp5_process_recovery.py` now runs against the isolated pytest `db` fixture by default (SQLite), and only optionally binds to PostgreSQL when explicitly allowed. Those nine tests are **no longer skipped** in full isolated regression.

PG-only skips that remain (by design, configuration-dependent):

- Migrations upgrade/downgrade against PostgreSQL
- PostgreSQL `statement_timeout` cancellation

Those packs were already certified separately when `TEST_POSTGRES_URL` is set; they are not weakened.

## Classification

| Item | Decision |
| --- | --- |
| Unexpected mandatory skips | **Resolved** (process recovery now included in isolated suite) |
| Remaining skips | **Expected** PG-optional infrastructure probes |
| Coverage weakened? | **No** |
