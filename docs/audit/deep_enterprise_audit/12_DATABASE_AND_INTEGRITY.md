# 12 — Database and integrity

---

## Schema

| Item | Value |
|------|-------|
| Migrations | **41** files under `backend/alembic/versions/` |
| Head revision | `20261107_0041_monetization_catalogue_staff.py` |
| Local `alembic current` | **0041 (head)** (SQLite dev) |
| Production `alembic current` | **0040 (head)** (SSH 2026-12-01) |

---

## Drift issue

### AUDIT-DEEP-019 — Production not on 0041

| Field | Value |
|-------|--------|
| **Severity** | HIGH |
| **Evidence** | SSH `alembic current` → 0040; local → 0041 |
| **File** | `backend/alembic/versions/20261107_0041_monetization_catalogue_staff.py` |
| **Impact** | Monetization staff/catalogue tables out of sync with deployed code if newer backend deployed without migrate |
| **Resolution** | `alembic upgrade head` on PostgreSQL after backup — **not executed in audit** |

---

## Integrity controls

| Control | Evidence |
|---------|----------|
| Foreign keys / ORM models | `backend/app/models/*` |
| Migration tests | `test_migrations.py` (CI Postgres optional via `TEST_POSTGRES_URL`) |
| Billing event idempotency | `billing` models migration 0007 |
| SQLite auto-upgrade on dev only | `main.py` lifespan L35–41 when `APP_ENV in (development, test)` |

**Note:** Production uvicorn logs showed alembic on startup (journal sample) — auto-upgrade in **development** mode may run migrations at boot; still ended at 0040 → deploy artefact may be **older commit** or migration 0041 not shipped.

---

## PostgreSQL vs SQLite

| Env | Engine |
|-----|--------|
| Dev default | SQLite (`config.py`) |
| Production validator | Requires PostgreSQL when `APP_ENV=production` |
| Production actual | PostgreSQL (Alembic `PostgresqlImpl` in logs) |

---

## Backup / restore

- Script: `scripts/backup_postgres.sh`
- **No restore drill evidence** (AUDIT-DEEP-008)

---

## Verdict

Schema management is **mature in repo**; **production migration and backup posture is NO-GO** for enterprise until 0041 applied and restore tested.