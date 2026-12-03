# Phase 16.3 — Final security remediation audit

Hosted staging was not deployed. Production was not deployed. Live integrations were not enabled. Phase 17 was not started. Protected flags in the staging Compose environment are false.

## 1. Baseline

`docs/PHASE16_3_BASELINE_SECURITY_AUDIT.md`. The development image runs as root. The old staging file interpolated database and Redis passwords and had no worker health check.

## 2. Files changed

- `backend/Dockerfile.staging` — new staging image.
- `backend/docker/staging_secrets.py`, `staging_entrypoint.py`, `worker_healthcheck.py`, and the Postgres and Redis shell scripts.
- `docker-compose.staging.yml` — secrets, non-root app user, worker health check, loopback Nginx.
- `deploy/staging.env.example` — non-secret defaults only.
- `deploy/secrets/README.md` — file names, no values.
- `.gitignore` — ignores `deploy/secrets/*` except the README.
- `.gitattributes` — shell scripts use LF.
- `backend/tests/test_staging_container_config.py`
- `backend/Dockerfile` and `docker-compose.yml` were not changed.
- HSTS files were not changed.

## 3. Non-root implementation

**IMPLEMENTED BUT NOT RUNTIME VALIDATED.** Staging image user is `10001:10001`. The development image is unchanged.

## 4. Runtime UID

**NOT RUN.** The Docker engine is not running, so no container process was inspected.

## 5. Secret injection

**IMPLEMENTED AND VALIDATED** at the file and unit-test layer. The entrypoint builds the environment variables the application already uses. A booted process receiving them is **NOT RUN**.

## 6. Secret exposure

**IMPLEMENTED AND VALIDATED** for the rendered Compose JSON and Git. Temporary secret files were deleted. No live credential was committed. Compose no longer puts passwords in command arguments.

## 7. Worker health

**IMPLEMENTED BUT NOT RUNTIME VALIDATED.** Exit codes are unit-tested. A live worker was not started.

## 8. Internal network

**IMPLEMENTED AND VALIDATED** in the rendered config. Postgres, Redis, ClamAV, the API, and the worker have no host ports.

## 9. Port exposure

**IMPLEMENTED AND VALIDATED** in the rendered config. The only publish is `127.0.0.1:8088`. A host scan was **NOT RUN**.

## 10. Storage permissions

**IMPLEMENTED BUT NOT RUNTIME VALIDATED.** Ownership is declared. No container write or restart was performed. Backup storage is not mounted and no restore was claimed.

## 11. Compose validation

**IMPLEMENTED AND VALIDATED** as a static render. `docker compose -f docker-compose.staging.yml config --quiet` exit 0. The stack was not started.

## 12. Security regression

**IMPLEMENTED AND VALIDATED** by the existing suite. No authentication, CSRF, cookie, tenant, or upload code was changed.

## 13. Backend tests

**IMPLEMENTED AND VALIDATED.** 736 passed, 2 skipped, exit 0. The PostgreSQL migration and statement-timeout tests were **NOT RUN**.

## 14. Frontend build

**IMPLEMENTED AND VALIDATED.** Typecheck and production build exit 0.

## 15. Docker Engine

**BLOCKED.** Client 29.9.2. `docker version` exit 1. Image build and container runtime were **NOT RUN**.

## 16. Remaining blockers

No staging host, SSH target, hostname, DNS authorization, TLS, running ClamAV, alert webhook, or backup volume. Image tags are not digests. Official Postgres, Redis, Nginx, and ClamAV images were not switched to uid 10001. The staging Postgres role in this Compose file is still the image's database owner. Capability drops on those official images were not applied.

## 17. Commands

| Command | Exit |
| --- | --- |
| `docker version` | 1 |
| `docker compose -f docker-compose.staging.yml config --quiet` | 0 |
| `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | 0 |
| `npm run typecheck` and `npm run build` | 0 |

## 18. Recommendation

Accept the static staging configuration and the local regression. Do not accept runtime non-root proof, a booted worker health check, or hosted staging. Phase 16.2 remains blocked until the owner supplies infrastructure and the engine can build `backend/Dockerfile.staging`.
