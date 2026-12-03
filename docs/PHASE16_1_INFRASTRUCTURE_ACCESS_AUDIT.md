# Phase 16.1 — Infrastructure access audit

Stage 0. No application code was changed for this document.

## Resources that exist

| Resource | Evidence |
| --- | --- |
| This workstation and the repository | `C:\xampp\htdocs\applyxainew` |
| Development SQLite | `storage/applyxai.db`, Alembic `0052` |
| Disposable PostgreSQL 18 | Port 5433, data under the temp directory. Not a staging server. Stopped after Phase 16. |
| Developer Redis | `127.0.0.1:6379` answered in Phase 16. Not isolated. |
| Docker CLI 29.9.2 | `docker version` shows the client. The engine pipe `dockerDesktopLinuxEngine` is not running. |
| Development Compose | `docker-compose.yml`. Publishes 5432, 6379, and 8000. Embeds the password `applyxai` and development signing secrets. `APP_ENV=development`. |
| Image build | `backend/Dockerfile`, `python:3.12-slim`, runs as root, no health check. |
| Nginx files | `scripts/nginx/applyxai.conf`, security headers, and the uninstalled edge file. |
| Environment template | `.env.example`. `.gitignore` ignores `.env` and `.env.*` except `.env.example`. |
| Backup template | `scripts/backup_postgres.sh`. Not scheduled. |
| Alerts | `operational_alerts.py`. JSONL file, three webhook attempts, in-memory dedupe. |
| ClamAV client | `resume_malware_scan.py`. `CLAMAV_HOST` empty. No daemon. |
| Runbooks | `docs/PHASE15_DEPLOYMENT_RUNBOOK.md`, `docs/PHASE15_ROLLBACK_INCIDENT_RUNBOOK.md`. |

## Resources that do not exist

Staging VPS, SSH, domain, DNS account, TLS account, isolated Redis, ClamAV daemon, alert webhook, secrets manager, scheduled encrypted backup, and a hosted staging database.

## Tooling

Docker Compose config can be rendered by the CLI. Containers cannot be started while the engine is stopped. This phase will not start the engine and will not run `docker-compose.yml`.

## Credentials, by type only

Database password, Redis password, `SECRET_KEY`, `JWT_SECRET`, `FERNET_PREVIOUS_SECRETS`, SMTP password, payment secrets, AI provider keys, WhatsApp secrets, alert webhook URL, and SSH private keys. None of these will be copied into the phase documents.

## Risks

- Starting the current Compose file binds host ports 5432 and 6379.
- The image has no non-root user. Forcing uid 1000 without a matching user and writable storage was not tested, so the shared Dockerfile stays root and the staging file does not set `privileged`.
- HSTS `includeSubDomains` remains only in the prepared apex snippet.

## Plan

1. Add `docker-compose.staging.yml` with no database or Redis host ports, required environment variables, health checks, and pinned image tags. Leave `docker-compose.yml` as the development file.
2. Add `deploy/staging.env.example` with placeholders.
3. Document architecture, provisioning, ClamAV, HTTPS, backup, alerts, and the owner checklist.
4. Validate Compose statically if the CLI can render it without the engine.
5. Run the backend suite and the frontend typecheck and build. Do not touch `storage/applyxai.db` or port 6379.
