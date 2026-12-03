# Phase 16 — Staging infrastructure

**Status: BLOCKED.** No staging server, domain, SSH access, DNS account, or secrets manager was available. Nothing was deployed.

`docker-compose.yml` is a local development sketch. It publishes ports 5432 and 6379, sets `APP_ENV=development`, and stores development passwords in the file. It was not started. Starting it on this workstation would collide with a local PostgreSQL install and with the developer Redis.

What a later operator needs before this document can be marked hosted:

- A host that is not this workstation and not production.
- PostgreSQL and Redis that are not `storage/applyxai.db`, not port 5432, and not `127.0.0.1:6379`.
- Secrets supplied by the environment: `SECRET_KEY`, `JWT_SECRET`, `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS`, payment secrets.
- `APP_ENV=production` on that host so startup fails closed. The settings type has no separate `staging` value.
- The six protected flags false.
- Private file storage outside the web root.
- The deployment and rollback runbooks in `docs/PHASE15_DEPLOYMENT_RUNBOOK.md` and `docs/PHASE15_ROLLBACK_INCIDENT_RUNBOOK.md`.

Disposable PostgreSQL on port 5433 was used for migration and restore evidence. That cluster is not a hosted staging environment, and it was stopped.
