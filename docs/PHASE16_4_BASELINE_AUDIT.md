# Phase 16.4 — Baseline audit

The Phase 16.3 reports still match the repository.

| Claim | Current file |
| --- | --- |
| Development image has no `USER` | `backend/Dockerfile` starts `FROM python:3.12-slim` and has no `USER` |
| Staging image is uid 10001 | `backend/Dockerfile.staging` sets `USER 10001:10001` and the staging entrypoint |
| Staging Compose builds that Dockerfile | `docker-compose.staging.yml` uses `dockerfile: backend/Dockerfile.staging` for the API and the worker |
| API and worker drop all capabilities | Both services set `user: "10001:10001"` and `cap_drop: [ALL]` |
| Passwords are not Compose interpolations | No `${POSTGRES_PASSWORD}`, `${REDIS_PASSWORD}`, `--requirepass`, or Redis `-a` in the staging Compose file |
| Secret files are gitignored | `.gitignore` ignores `deploy/secrets/*` and keeps `deploy/secrets/README.md` |
| Worker health check is configured | The worker service has a health check whose command is the worker health module |
| Only loopback HTTP is published | The only `ports` entry is `127.0.0.1:8088:80` |
| Development Compose was not reused | `docker-compose.yml` still publishes its own ports and was not started |
| HSTS was not weakened | `scripts/nginx/applyxai-security-headers.conf` still sets `includeSubDomains`. The staging HTTP file does not |

No application code was changed for this audit.
