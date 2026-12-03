# Phase 16.1 — PostgreSQL and Redis provisioning

These steps are for a future staging host. They were not run against port 5432, the development SQLite file, or the developer Redis on port 6379.

## PostgreSQL

Use PostgreSQL 16 or 18. The staging image pin is `postgres:16.11-alpine`. The disposable proof in earlier phases used PostgreSQL 18 on port 5433.

1. Create a database and a role that is not a superuser. Grant that role connect and the schema it will own.
2. Set `DATABASE_URL` to that role. Passwords in the URL must be percent-encoded.
3. Run `alembic -c backend/alembic.ini upgrade head` and read `alembic_version`.
4. Leave `DATABASE_STATEMENT_TIMEOUT_MS` at 30000. Set it to 0 only for a maintenance process that runs a long migration.
5. Confirm `GET /api/health` after the API starts.
6. Take backups with `scripts/backup_postgres.sh` or `pg_dump -Fc` into storage that is not the database volume. Restore into a new database first.

Connection pooling stays at the SQLAlchemy default with `pool_pre_ping`. No pool size change was made.

## Redis

Use a new instance. The staging image pin is `redis:7.4.2-alpine` with a password, AOF, a 256 MB cap, and `noeviction` so Celery tasks are not evicted silently.

`REDIS_URL` and `RATE_LIMIT_STORAGE_URL` use database numbers 0 and 1 on that instance. Do not reuse `127.0.0.1:6379`.

Health is `redis-cli -a <password> ping` inside the network. The password is not written into this document.

Celery remains `backend.app.worker`. No second broker is defined.
