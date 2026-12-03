# Phase 16.3 — Baseline security audit

Recorded before the remediation edits. Docker Engine was not running: `docker version` printed client 29.9.2, an empty server version, and exit 1.

## Images

| File | Runtime user | Entrypoint |
| --- | --- | --- |
| `backend/Dockerfile` | Root. No `USER` directive. | Image `CMD` is `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000` |
| Frontend | No Dockerfile. Vite builds static files outside Compose. | None |

`docker-compose.yml` builds `backend/Dockerfile` for the API and the worker. It was not modified and was not started. It publishes host ports 5432, 6379, and 8000 and embeds the development database password and development signing secrets.

`docker-compose.staging.yml` builds the same root image. API and worker have no `user` key.

## Filesystem

The image `WORKDIR` is `/app`. `STORAGE_DIR` defaults to the repository `storage` directory. Staging mounts named volume `staging-storage` at `/app/storage`. No separate runtime directory, log directory, or backup volume is declared. The worker command does not move the Celery beat schedule out of `/app`.

## Secrets

Staging Compose interpolates `POSTGRES_PASSWORD` and `REDIS_PASSWORD` into `DATABASE_URL`, `REDIS_URL`, `RATE_LIMIT_STORAGE_URL`, the Redis `requirepass` argument, and the Redis health check `-a` argument. `deploy/staging.env` is optional and gitignored. `deploy/staging.env.example` contains `REPLACE_` placeholders, not live secrets. The application reads database, Redis, and signing values from environment variables through `backend.app.core.config.Settings`.

## Worker health

The worker service has no health check. The command is `celery -A backend.app.worker worker -B --loglevel=info`. API health is `GET /api/health`, which runs `SELECT 1`. Postgres uses `pg_isready`. Redis uses `redis-cli ping`. ClamAV uses `clamdcheck`.

## Ports and privileges

Staging Postgres, Redis, ClamAV, the API, and the worker publish no host ports. Nginx publishes `127.0.0.1:8088:80` and mounts `scripts/nginx/staging.prepared.conf`, which is HTTP and has no HSTS header. Every staging service sets `no-new-privileges:true`. None sets `privileged`. None drops capabilities. Restart policy is `unless-stopped` except that Nginx, Postgres, Redis, ClamAV, API, and the worker all set it. Images are version tags, not digests: `postgres:16.11-alpine`, `redis:7.4.2-alpine`, `clamav/clamav:1.4`, `nginx:1.27.4-alpine`, `python:3.12-slim`.

## Feature flags

Code defaults are false for `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, and `DESTINATION_INTEGRATIONS_ENABLED`. The staging example sets the same flags false. `APP_ENV` in the staging file is forced to `production` by Compose.
