# Baseline DB / Redis findings — 2026-12-08

## PostgreSQL `127.0.0.1:5435` (`applyxainew-dev-postgres`)

| Database | State | Action taken |
| --- | --- | --- |
| `applyxainew_dev` | **Empty** — public schema, **0** relations, no `alembic_version` | **No stamp, no drop, no migrate.** Correct for unused local volume; not wrong-DB Pro. |
| `applyxainew_test` | Disposable — had empty `alembic_version` table (0 rows) before cert | Used for migration certification only |
| `postgres` / templates | Present | Untouched |

**Classification of missing `alembic_version` on `applyxainew_dev`:** empty / never migrated — **not** partially initialized application schema, **not** initialized outside Alembic, **not** ApplyX Pro.

**Migration certification (disposable `applyxainew_test` only):**

- Fresh upgrade base → head (`0074`) via `test_migrations[postgresql]` — **PASS**
- Downgrade to base + re-upgrade path exercised by same test — **PASS**
- `test_postgres_safety.py` — **PASS**
- Evidence: `baseline_version_migration_redis.txt`

No destructive repair of `applyxainew_dev` required.

## Redis `127.0.0.1:6380` (`applyxainew-dev-redis`)

| Check | Result |
| --- | --- |
| TCP open | Yes |
| `requirepass` | Configured |
| Authenticated PING | PONG |
| Unauthenticated use | Rejected (NOAUTH) — prior session |
| Isolation convention | Port **6380** (not Pro 6379); Celery isolation tests pass |

Credentials are not recorded in this report. Configure via `.env.dev` / process env only (`REDIS_URL=redis://:<password>@127.0.0.1:6380/0`).

## Version authority

| Source | Role |
| --- | --- |
| Repo-root `VERSION` | **Authoritative** product version (`1.2.27`) |
| `Settings.APP_VERSION` | Defaults from `VERSION` via `_product_version_from_file()` |
| Local `.env` `APP_VERSION` | Was overriding to `0.1.0`; aligned to `1.2.27` (gitignored; not committed) |
| `Settings.APP_VERSION` hardcoded `0.1.0` | Removed |
| Desktop `PRODUCT_VERSION` | Already synced to `1.2.27` |
| Do not bump to 1.3.0 yet | Confirmed |
