# Phase 16.1 — Staging deployment architecture

One application. No new microservice and no second queue.

| Piece | Responsibility | Network |
| --- | --- | --- |
| Nginx | Reverse proxy for `/api/`. Static frontend is built outside this file and is not served until a host is chosen. | Loopback port 8088 to the internal network |
| API | FastAPI. Health at `/api/health`. | Internal, port 8000 |
| Worker | Existing Celery app, including beat | Internal |
| PostgreSQL 16 | Application data | Internal, no host port |
| Redis 7 | Broker and rate-limit storage | Internal, no host port |
| ClamAV | Resume scanning when the daemon is healthy | Internal, port 3310 |

Startup order is health-gated: Postgres and Redis before the API and worker, API before Nginx. Shutdown is `docker compose stop`. Volumes remain. Worker drain is still the flag and lease behavior in the application, not a new queue.

Secrets enter through the process environment or `deploy/staging.env`. The Compose file does not contain them. `APP_ENV=production` makes startup fail closed.

Backups read the Postgres volume or run `pg_dump` from a one-off container on the internal network. Encryption keys stay in the secrets store, not in the dump volume.

This architecture is prepared. It was not deployed.
