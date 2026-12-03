# Phase 16 — Initial infrastructure audit

Stage 0 only. No application code was changed for this document.

**Hosted staging access:** not found. No staging host, SSH target, DNS credential, or TLS account is in the repository. Hosted validation is blocked before implementation.

## What exists

| Component | Location | Behavior | Dependency |
| --- | --- | --- | --- |
| Settings | `backend/app/core/config.py` | `APP_ENV` is development, test, or production. Production fails closed. | `.env` for local development. SQLite URL. |
| Startup probe | `backend/app/core/startup_validation.py`, `backend/app/main.py` | Production runs `SELECT 1` and refuses a missing Redis URL or short encryption secret. | Not called for development. |
| Diagnostics | `GET /api/admin/operations/diagnostics` | Booleans and flags. `malware_scanning_operational` is false. | Admin and platform host. |
| Health | `GET /api/health` | `SELECT 1`. On failure, emits `database_unavailable` and returns 503. | Database. |
| PostgreSQL timeout | `backend/app/core/database.py` | `pool_pre_ping`. PostgreSQL connections set `statement_timeout` from `DATABASE_STATEMENT_TIMEOUT_MS` (30000). | Disposable proof on port 5433 in Phase 15.1. Port 5432 was not used. |
| Alembic | `backend/alembic/versions/` through `0052` | Dev SQLite is at `0052`. `0040` cannot replay on SQLite. | PostgreSQL for a full chain. |
| Redis / Celery | `backend/app/worker.py` | One broker, `settings.REDIS_URL`. Beat schedules recovery and discovery. Those tasks no-op while flags are false. | Developer Redis is listening on `127.0.0.1:6379`. It is not a disposable instance. |
| Uploads | `backend/app/services/resume_malware_scan.py` | Empty `CLAMAV_HOST` skips scanning. A configured host that fails raises `SCAN_UNAVAILABLE`. `FOUND` rejects the file. | Port 3310 timed out in Phase 15.1. |
| Alerts | `backend/app/services/operational_alerts.py` | In-memory list, 60-second dedupe, one webhook attempt, empty `ALERT_WEBHOOK_URL` records local-only. | Lost on process exit. |
| Encryption | `platform_settings_service.py` | Fernet from `SECRET_KEY`. `FERNET_PREVIOUS_SECRETS` decrypts older ciphertext. | Dev key was not rotated. |
| Backup script | `scripts/backup_postgres.sh` | Manual `pg_dump` template. Optional S3 upload. Not scheduled. | No cron in this workspace. |
| Nginx | `scripts/nginx/applyxai.conf`, `applyxai-security-headers.conf`, `applyxai-edge.prepared.conf` | Apex redirect and HSTS `includeSubDomains` are prepared. The edge file says not to install it until a wildcard certificate exists. | Not installed by this phase. |
| Compose | `docker-compose.yml` | Postgres 16, Redis 7, API, worker. Publishes host ports 5432 and 6379. Contains development passwords and `APP_ENV=development`. | Must not be started on this workstation. It would bind the same ports as a local PostgreSQL install and the developer Redis. |
| Tenant flag | `tenant_context.py` | `TENANT_ENFORCEMENT` false returns before membership checks. `institutes.id` is the key on the enforced path. | Flag stays false. |
| Execution | Phase 11–14 orchestrator | One state machine. Mock confirmation is not `submitted`. | Flags false. |

## Security controls already present

Production rejects SQLite, wildcard CORS, wildcard proxies, insecure cookies, memory Redis, and SQL echo. Session cookies are host-only and HttpOnly for access and refresh. CSRF is required when an auth cookie is present. Destination adapters for non-mock methods stay blocked. Resume download checks the owner.

## Missing access

- Staging VPS, SSH, and a staging domain.
- DNS credentials.
- A certificate account.
- A staging PostgreSQL instance separate from port 5432 and from the disposable test cluster.
- A Redis instance that is not `127.0.0.1:6379`.
- A secrets manager.
- Off-site backup storage.
- A ClamAV daemon.
- An alert webhook.

## Sequence after this audit

1. Do not deploy. Write the staging and HTTPS documents as blocked, with the prepared files cited.
2. Re-run disposable PostgreSQL migration, timeout, and restore on port 5433 only.
3. Leave the developer Redis running. Do not flush it.
4. Keep malware scanning false. Do not invent a clean scan.
5. Persist alert records and bound webhook retries. A local receiver is not external delivery.
6. Document encryption recovery and run the existing disposable ciphertext tests. Do not rotate the development key.
7. Run tenant tests with the flag only inside the test process.
8. Run execution tests against the local mock only.
9. Run the full backend suite and the frontend typecheck and build.

`docker-compose.yml` is not a staging environment and will not be started.
