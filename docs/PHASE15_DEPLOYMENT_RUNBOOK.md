# Phase 15 — Deployment runbook

This runbook is for a future authorized deployment. Phase 15 did not execute it.

## Prerequisites

- A PostgreSQL 16+ database that is not the development SQLite file and not port 5432 on this workstation unless that instance is explicitly the production cluster.
- Redis for `REDIS_URL` and `RATE_LIMIT_STORAGE_URL`.
- `APP_ENV=production`.
- `SECRET_KEY` and `JWT_SECRET` of at least 32 characters, from a secrets manager.
- `DATABASE_URL` using PostgreSQL.
- `CORS_ORIGINS` as an explicit list of `https://` origins.
- `TRUSTED_PROXY_IPS` limited to the reverse proxy.
- `COOKIE_SECURE` left unset or true.
- `PAYMENT_PROVIDER` set to `razorpay` or `stripe` with all three payment secrets, or do not start production.
- All six protected flags false: `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, `DESTINATION_INTEGRATIONS_ENABLED`.
- Private file storage on a volume that is not the public web root.
- TLS certificates for the apex and every hostname covered by HSTS `includeSubDomains` before the prepared Nginx file is installed.

## Procedure

1. Restore or create the empty production database.
2. Run `alembic -c backend/alembic.ini upgrade head` against that database. Confirm `alembic_version` is `0052` or a later accepted revision.
3. Start Redis. Confirm the URL is not a memory URL.
4. Start the API. The process must exit if `assert_production_runtime` fails. Do not bypass the exception.
5. Confirm `GET /api/health` returns success from the proxy, not from an exposed application port.
6. Sign in as a platform administrator and open `GET /api/admin/operations/diagnostics`. Confirm the six flags are false and `live_submission_enabled` is false.
7. Start Celery with the same environment. Discovery and browser recovery stay idle while the flags are false.
8. Do not start the Playwright worker while `PLAYWRIGHT_RUNTIME_ENABLED` is false.
9. Install Nginx only after certificates exist. Do not publish port 8000 on a public interface.
10. Schedule `pg_dump` and a restore drill on a second database before calling the service live.

LinkedIn and Naukri stay rejected and blocked. Do not enable a non-mock destination.
