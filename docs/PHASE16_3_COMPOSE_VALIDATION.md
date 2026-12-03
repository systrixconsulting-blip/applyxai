# Phase 16.3 — Compose validation

Command:

`docker compose -f docker-compose.staging.yml config --quiet`

Exit code: **0**. The engine was not running. This render does not start containers and does not deploy the stack.

Redacted inspection of `config --format json`, with secret file contents checked and then discarded:

- Images: `alpine:3.20`, `postgres:16.11-alpine`, `redis:7.4.2-alpine`, `clamav/clamav:1.4`, `applyxai-staging-app:local` from `backend/Dockerfile.staging`, `nginx:1.27.4-alpine`. Tags are not digests. `python:3.12-slim` and `clamav/clamav:1.4` still move.
- API and worker user `10001:10001`, `cap_drop` includes `ALL`, health checks present.
- Worker health command ends in `backend.docker.worker_healthcheck`.
- Postgres, Redis, ClamAV, API, and worker have no host ports.
- The only published port is Nginx `127.0.0.1:8088`.
- Secret names are file references: `postgres_password`, `redis_password`, `secret_key`, `jwt_secret`, `payment_key_id`, `payment_secret`, `payment_webhook_secret`.
- Restart: `unless-stopped` on the long-running services. `storage-init` is `no`.
- Volumes: `staging-pg`, `staging-redis`, `staging-storage`, `staging-runtime`.
- API and worker depend on healthy Postgres and Redis and on a completed storage init.
- No memory or CPU limits are set. The host size is unknown, so none were invented.
- No `privileged` flag.

`docker-compose.yml` was not validated as a staging file and was not started.
