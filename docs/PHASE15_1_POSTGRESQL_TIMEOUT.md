# Phase 15.1 — PostgreSQL statement timeout

`DATABASE_STATEMENT_TIMEOUT_MS` defaults to `30000`. On each new PostgreSQL connection the engine runs `SET statement_timeout` to that many milliseconds. SQLite connections do not receive the setting.

`0` disables the timeout for a maintenance process, including a long Alembic run. The value is read from the process environment. It was not applied to port 5432.

A cancelled statement raises `OperationalError`. The test rolls the transaction back and then runs `SELECT 1` on the same connection.

| Command | Environment | Passed | Failed | Skipped | Exit |
| --- | --- | --- | --- | --- | --- |
| `pytest backend/tests/test_statement_timeout.py::test_postgres_cancels_a_statement_and_rolls_back` with `TEST_POSTGRES_URL` on database `applyxai_phase151`, port 5433 | PostgreSQL 18 | 1 | 0 | 0 | 0 |
| `pytest backend/tests/test_statement_timeout.py::test_sqlite_engine_has_no_statement_timeout` | SQLite | 1 | 0 | 0 | 0 |

The disposable database was dropped and the cluster was stopped. The development SQLite file stayed at Alembic `0052`.
