# Phase 2 — Environment validation — PR-20261207

**Evidence file:** [`_cmd_evidence_phase1_2.txt`](./_cmd_evidence_phase1_2.txt)

## Results

| Check | Result | Evidence |
|-------|--------|----------|
| Python (venv) | **PASS** — 3.12.10 | `_cmd_evidence_phase1_2.txt` |
| Node / npm | **PASS** — Node v26.13.0 / npm 11.20.0 | same |
| Docker CLI | **PASS WITH LIMITATIONS** — Client 29.10.1 present | same |
| Docker daemon | **PASS** — Docker Desktop up; compose stack healthy (remediation 2026-12-07) | `docker compose --env-file .env.dev -f docker-compose.dev.yml ps` |
| WSL | **PASS WITH LIMITATIONS** — Default distro `docker-desktop`, version 2 | same |
| Alembic code tip | **PASS** — 74 revision files; tip `0074` | same |
| `TEST_POSTGRES_URL` | **PASS** — `postgresql+psycopg://applyxainew_test@127.0.0.1:5435/applyxainew_test` via `.env.dev` | safety + migration pytest |
| Isolated Redis | **PASS** — `applyxainew-dev-redis` healthy on `127.0.0.1:6380` (`PONG` with auth) | compose + redis-cli |
| PostgreSQL ports 5432/5434/5435 | **PASS** — ApplyX PG on **5435 only** (`applyxainew-dev-postgres` healthy) | compose + `pg_isready` |
| Local API `:8010` | **UP** — health 200, `env: development` | health probe |
| OpenAPI `/api/docs` | **EXPOSED** on local server (200) | expected for development; **must be off in production** |
| Celery app import | **PASS** — 26 tasks; 10 beat entries | import probe |
| Disk C:/D: | **PASS** — ~107 GB / ~3681 GB free | disk probe |
| Settings defaults (redacted) | Discovery/destination/Playwright/Naukri/ranker **True**; monetization flags **False**; `PAYMENT_PROVIDER=null`; SQLite DATABASE_URL | settings snapshot |
| Secrets present locally | SECRET_KEY / JWT_SECRET **set** (lengths only logged) | settings snapshot — values not recorded |

## Isolation verdict

**Controlled automated testing against SQLite in-process pytest is allowed.**

**Remediated 2026-12-07:** Docker Compose PG/Redis stack is up on isolated ports **5435/6380**. W0-05 live Postgres upgrade→drift→downgrade matrix **PASS** (`14` postgres_safety + migration tests).

**Still blocked / deferred:**

- Staged load tests requiring Redis workers at scale (Phase 10 / `DEF-015`)
- Browser-pool compose services (not required for DEF-005)

**Do not** run destructive migration or load tests against any shared production database. None were attempted.

## Unsafe-test gate

Per mandate: unsafe external load / live board submit / real payment / real email tests were **not** run.
