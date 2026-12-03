# Phase 17.2 — PostgreSQL Validation & Test Isolation Audit

**Execution Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp`
**Alembic Head:** `0052` (`20261203_0052_destination_permissions.py`)
**Status:** **GUARDS IMPLEMENTED & VERIFIED · LIVE POSTGRES RUNTIME BLOCKED BY VT-x/WSL2**

---

## 1. Test Database Safety Guard Implementation (`M17.2-D`)

Created `backend/tests/postgres_safety.py` (`validate_test_postgres_url(raw_url: str)`) and enforced it before any engine connection or `command.downgrade("base")` in both `backend/tests/test_migrations.py` and `backend/tests/test_statement_timeout.py`:

| Safety Rule | Enforced Check | Rejects |
|---|---|---|
| Backend driver | `parsed.get_backend_name() == "postgresql"` | `sqlite://`, non-Postgres URLs |
| Host identity | `host == "127.0.0.1"` | Remote hosts, public IPs, ambiguous `localhost` |
| Reserved / Applyxaipro port block | Port `5434` and `5432` **unconditionally forbidden**; requires `5435` locally (CI override `ALLOW_CI_TEST_POSTGRES_PORT=1` still forbids `5434`/`5432`) | Port `5434` (`Applyxaipro`), `5432`, unintended host ports |
| Database identity | Must match `applyxainew_test` / `applyxai_test`; rejects `prod`, `production`, `staging`, `applyxaipro`, `postgres`, `applyxainew_dev` | Production, staging, dev, and `Applyxaipro` DBs |
| Least-privilege role | Must be `applyxainew_test` / `applyxai_test`; rejects `postgres`, `applyxaipro`, `applyxai_staging`, `applyxai_dev`, `applyxainew_dev`, `root`, `admin` | Superuser / unrelated DB accounts |
| Password check | Non-empty and must not start with `REPLACE_` | Blank or template placeholder passwords |

### Automated Safety Unit Verification
Executed `.\venv\Scripts\python.exe -m pytest backend/tests/test_postgres_safety.py -v`:
- **13 / 13 passed** (`0` failed) validating acceptance of `127.0.0.1:5435/applyxainew_test` (`applyxainew_test` role) and explicit `ValueError` rejection across all 12 unsafe URL patterns (`5434`, `5432`, `localhost`, `10.0.0.5`, `postgres`, `applyxainew_dev`, `applyxaipro`, `applyxai_staging`, placeholder password, SQLite).

---

## 2. Role & Schema Isolation Provisioning (`backend/docker/dev-postgres-init.sh`)

- `docker-compose.dev.yml` mounts `backend/docker/dev-postgres-init.sh` (LF-only, `1,409` bytes) into `postgres:16.11-alpine`.
- Creates dedicated least-privilege role `$APPLYXAINEW_TEST_DB_USER` (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT`) owning only `applyxainew_test`, revoking `PUBLIC` privileges on database and `public` schema, completely isolated from `applyxainew_dev` and never touching `storage/applyxai.db`.

---

## 3. Alembic Chain & SQLite Compatibility Verification

| Check | Result | Notes |
|---|---|---|
| Alembic revision DAG (`ScriptDirectory.from_config`) | **Passed** (`head = ['0052']`, `52` revisions) | Linear chain `0001` through `0052`; zero multiple-head branches |
| `backend/tests/test_migrations.py` (`sqlite` param) | **Passed** (`1 passed`) | Confirms historical `0040` `NotImplementedError` constraint-alter disposition preserved without rewriting history |
| `backend/tests/test_migrations.py` (`postgresql` param) | **Skipped (Blocked)** | Skipped cleanly when `TEST_POSTGRES_URL` unset (`applyxainew-dev-postgres` cannot start until BIOS VT-x + WSL2 repaired) |
| `backend/tests/test_statement_timeout.py` (`sqlite`) | **Passed** (`1 passed`) | Confirms SQLite unaffected |
| `backend/tests/test_statement_timeout.py` (`postgresql`) | **Skipped (Blocked)** | Deferred to live `applyxainew-dev-postgres` activation |
| `storage/applyxai.db` integrity | **Preserved** (`32,825,344` B) | Untouched; not migrated to PostgreSQL |

---

## 4. Exact Post-VT-x/WSL2 Verification Commands

Once `docker-compose.dev.yml` is started with local `.env.dev` credentials:
```powershell
$env:TEST_POSTGRES_URL = "postgresql+psycopg://applyxainew_test:<local-test-pw>@127.0.0.1:5435/applyxainew_test"
.\venv\Scripts\python.exe -m pytest backend/tests/test_postgres_safety.py backend/tests/test_migrations.py backend/tests/test_statement_timeout.py -v
Remove-Item Env:TEST_POSTGRES_URL
```
Expected result once Docker Engine runs: **0 skips** across `test_migrations.py` (`0001`–`0052` upgrade, `user_profiles` drift check, clean downgrade to base) and `test_statement_timeout.py` (`pg_sleep(2)` cancelled at `200ms` with clean rollback).
