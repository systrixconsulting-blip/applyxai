# Phase 16.1 — Docker Compose security audit

`docker-compose.yml` is the development file. It was not started.

| Service | Development file | Staging file |
| --- | --- | --- |
| PostgreSQL | `postgres:16-alpine`, password in the file, host port 5432 | `postgres:16.11-alpine`, password from the environment, no host port |
| Redis | `redis:7-alpine`, no password, host port 6379 | `redis:7.4.2-alpine`, `--requirepass`, AOF, 256 MB, `noeviction`, no host port |
| API | `APP_ENV=development`, signing secrets in the file, host port 8000, root image | `APP_ENV=production`, secrets from `deploy/staging.env`, no host port |
| Worker | Same development secrets, Celery beat | Same production environment, no host port |
| ClamAV | Absent | `clamav/clamav:1.4` on the internal network only |
| Nginx | Absent | `nginx:1.27.4-alpine`, loopback `127.0.0.1:8088` only |

Neither file sets `privileged: true`. The staging services set `no-new-privileges`. Named volumes are `staging-pg`, `staging-redis`, and `staging-storage`. Restart policy is `unless-stopped`. Health checks cover Postgres, Redis, the API, and ClamAV.

The image still runs as root. A non-root user was not added to `backend/Dockerfile` because that file is shared with development and the change was not run in a container. The staging file does not grant extra capabilities.

Docker CLI 29.9.2 is installed. The engine was not running, so no container was created. Static rendering is recorded in `docs/PHASE16_1_LOCAL_VALIDATION.md`.
