# Phase 16.2-R — Owner readiness audit

Readiness only. No server was purchased. No host was contacted. No DNS record was changed. No container was started. Workstation PostgreSQL and the developer Redis were not treated as staging.

Evidence collected on this workstation during this phase:

- `deploy/staging.env` is absent.
- `STAGING_HOST`, `STAGING_SSH_HOST`, `STAGING_HOSTNAME`, `APPLYXAI_STAGING_HOST`, `DEPLOY_HOST`, `SSH_HOST`, and `ALERT_WEBHOOK_URL` are unset.
- No SSH client config exists.
- `%USERPROFILE%\.ssh\new-applyxai-key.pem` is an OpenSSH private key with no host, user, or port. It was not used. The key material was not printed.
- `%USERPROFILE%\.ssh\careernex.pem` is a different project and was not opened.
- Docker client 29.9.2 is installed. `docker version` could not read a server version. Exit 1. The engine pipe is absent.
- Nothing is listening on `127.0.0.1:3310`.

Configuration files are not running infrastructure. `docker-compose.staging.yml`, `deploy/staging.env.example`, and `scripts/nginx/staging.prepared.conf` do not make a host, database, or certificate exist.

## Stage 1 — Staging server

| Check | Status |
| --- | --- |
| Separate staging computer | MISSING |
| Host address | MISSING |
| Operating system | NOT TESTED |
| CPU, memory, disk | NOT TESTED. No staging disk exists, so no staging capacity is reported |
| SSH reachability | NOT TESTED. A private key file has no target |
| Non-root sudo account | MISSING |

This workstation is the development machine. Its hardware is not the staging baseline of 2 vCPU, 4 GB RAM, and 40 GB disk.

## Stage 2 — Domain and DNS

| Check | Status |
| --- | --- |
| Owner-controlled staging hostname | MISSING. The template uses `staging.example.invalid` |
| DNS zone access | MISSING |
| Ability to create records | NOT TESTED. No zone was opened and no record was written |
| Certificate issuance | MISSING |

## Stage 3 — Database

| Check | Status |
| --- | --- |
| PostgreSQL 16 or 18 for staging | MISSING |
| Dedicated staging database and least-privilege role | MISSING |
| Private network and credential injection | MISSING |
| Backup-ready storage | MISSING |

Local PostgreSQL on this workstation and the disposable cluster used in earlier phases are not staging.

## Stage 4 — Redis

| Check | Status |
| --- | --- |
| Dedicated staging Redis | MISSING |
| Authentication, AOF, private network | MISSING. Described in Compose, not running |
| Celery compatibility on that instance | NOT TESTED |

Port 6379 on this workstation was not contacted.

## Stage 5 — Storage

| Check | Status |
| --- | --- |
| Persistent upload storage | MISSING |
| Separate backup storage | MISSING |
| Encryption at rest | MISSING |
| Restore into an empty staging database | NOT TESTED |

Available staging capacity: none. No staging volume is mounted.

## Stage 6 — Security and operations

| Check | Status |
| --- | --- |
| TLS for a staging name | MISSING |
| Secret injection on a host | MISSING. The example file contains `REPLACE_` placeholders only |
| ClamAV | MISSING. Local port 3310 is closed. Fail-closed behavior stays in the application |
| HTTPS alert webhook | MISSING |
| Firewall on a staging host | NOT TESTED |
| Backup and restore access | MISSING |

## Stage 7 — Container remediation plan

Reviewed `backend/Dockerfile`, `docker-compose.staging.yml`, `scripts/nginx/staging.prepared.conf`, and `deploy/staging.env.example`. Nothing was rebuilt. The root-user issue is not fixed.

| Issue | Current file | Remediation before a staging start | Validation still required |
| --- | --- | --- | --- |
| API and worker run as root | `backend/Dockerfile` has no `USER` | Add `backend/Dockerfile.staging` with a dedicated uid and no package toolchain in the final layer. Point only `docker-compose.staging.yml` at it. Leave `docker-compose.yml` and `backend/Dockerfile` on the development path | `id` inside a built container, then a write to `/app/storage` and a restart |
| Volume ownership | `staging-storage` would be created by the root image | One root init that chowns the named volume to the app uid, then the app process stays non-root | File created before restart is readable after restart |
| Secrets rendered into Compose | `${POSTGRES_PASSWORD}` and `${REDIS_PASSWORD}` are interpolated into URLs and the Redis command | On the host, inject from an uncommitted file mode `0600`. Prefer an entrypoint that reads a secret file so `docker compose config` does not echo the password. Set `env_file.required: true` only on the host copy | `docker compose config` output contains no live secret. `deploy/staging.env` stays untracked |
| Internal services | Postgres, Redis, and ClamAV have no host ports. Nginx publishes `127.0.0.1:8088` with an HTTP config | Remove the loopback publish before any public path. Serve the staging name on TLS only. Do not install `staging.prepared.conf` as a public listener | Port scan of the host shows 443 and SSH only |
| Capabilities | `no-new-privileges:true`. No `cap_drop`. Not privileged | After the non-root image builds, drop all capabilities and add back only the set each official image needs | Health checks still pass |
| Health checks | Present for Postgres, Redis, API, ClamAV. Worker has none | Add a worker check that uses the existing Celery app and does not call an employer | Healthy status after a broker restart |
| Image tags | `python:3.12-slim` moves. `clamav/clamav:1.4` moves. The other tags name versions, not digests | Record image digests from the staging host after the first successful pull | `docker image inspect` digest stored outside Git |

`scripts/nginx/applyxai-security-headers.conf` was not edited. HSTS `includeSubDomains` stays off the staging HTTP file.

## Stage 9 — Restart gate

| Critical prerequisite | Status |
| --- | --- |
| Staging server | MISSING |
| SSH access | NOT TESTED |
| Non-root sudo account | MISSING |
| Owner-controlled hostname | MISSING |
| DNS authorization | MISSING |
| Isolated PostgreSQL | MISSING |
| Isolated Redis | MISSING |
| Secure secrets injection | MISSING |
| Persistent upload and backup storage | MISSING |

TLS, ClamAV, and the alert webhook are additional acceptance gates. All three are MISSING.

Phase 16.2 stays blocked. Hosted deployment was not attempted.
