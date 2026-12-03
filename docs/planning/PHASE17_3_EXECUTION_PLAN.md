# Phase 17.3 — Container Runtime Validation & Staging Hardening Plan

**Prepared Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp`
**Status:** **PLANNING ONLY — DO NOT EXECUTE WITHOUT PHASE 17.2 COMPLETION & OWNER HARDWARE/WSL2 ACTION**
**Monetization Phase 2:** **NO-GO** · **Production / Hosted Staging Deployment:** **UNAUTHORIZED**

---

## 1. Purpose & Entry Prerequisites

Phase 17.3 completes **Phase 16.4 runtime closure** and validates `docker-compose.dev.yml` + `docker-compose.staging.yml` runtime containers locally on `D:\Docker\data` once the workstation hardware virtualization and WSL2 blockers from Phase 17.2 are cleared.

### Mandatory Entry Gates (All Must Be Green Before Starting Phase 17.3)
1. **Owner BIOS action:** Enable Intel VT-x (`Virtualization Enabled In Firmware: Yes` via `systeminfo`, `HypervisorPresent: True`).
2. **Owner elevated WSL2 repair:** `wsl --update` succeeds, `wsl --status` exits `0` (`Default Version: 2`).
3. **Owner Docker storage relocation:** Docker Desktop disk image location verified at **`D:\Docker\data`**, `docker info` exits `0` (`OSType: linux`), `docker run --rm hello-world` passes.
4. **Phase 17.2 live PG + Redis completion:** Bring up `docker-compose.dev.yml` (`applyxainew-dev`), capture `postgres:16.11-alpine` & `redis:7.4.2-alpine` digests, and clear the final 2 PostgreSQL skips (`test_migrations.py` & `test_statement_timeout.py`) plus live `127.0.0.1:6380` Celery `applyxai.health_ping` round-trip.

---

## 2. Workstream Breakdown

### W17.3-A — Dev Infrastructure Live Parity Closure (Completing Blocked M17.2-C/D/E)
- Start `applyxainew-dev` (`127.0.0.1:5435` & `127.0.0.1:6380`, isolated `.env.dev`), verify `applyxainew_dev` and `applyxainew_test` least-privilege separation (`applyxainew_test` cannot query `applyxainew_dev` or `postgres`).
- Run `test_migrations.py` (`0001`–`0052` upgrade, `user_profiles` drift check, clean downgrade) + `test_statement_timeout.py` (`0` skips).
- Start isolated Celery worker (`-Q applyxainew.dev`) against `127.0.0.1:6380`, execute `applyxai.health_ping`, verify broker-stop fail-safe & restart recovery, verify zero connections to `5434` / `6379` / `8000` (`Applyxaipro`).

### W17.3-B — Staging Image Build & Container Hardening (`backend/Dockerfile.staging`)
- Build `applyxai-staging-app:local` from `backend/Dockerfile.staging`.
- **Non-root UID/GID verification:** Confirm `id` inside `api` and `worker` containers reports `uid=10001(applyxai) gid=10001(applyxai)`, never root (`0`).
- **Filesystem permissions & read-only rootfs compatibility:**
  - Verify `storage-init` provisions `/data/storage` and `/data/runtime` with `10001:10001` mode `750`.
  - Evaluate `read_only: true` + `tmpfs: [/tmp]` for `api` and `worker`, keeping ONLY `/app/storage`, `/app/runtime`, and `/tmp` writable.
  - Ensure `celery -A backend.app.worker worker -B -s /app/runtime/celerybeat-schedule` writes beat state strictly inside `/app/runtime` (never root/read-only `/app`).
- **Linux capability reduction:** Verify `cap_drop: [ALL]` and `security_opt: [no-new-privileges:true]` in live container `docker inspect` for every service.
- **Container image digest pinning:** Record exact `RepoDigests` (`@sha256:...`) for `postgres:16.11-alpine`, `redis:7.4.2-alpine`, `clamav/clamav:1.4`, `nginx:1.27.4-alpine`, `alpine:3.20`, and pin digests in `docker-compose.staging.yml` (preserving `postgres:16.11-alpine` & `redis:7.4.2-alpine` tags).

### W17.3-C — Secret-File Injection & Container Health
- Provision ephemeral local files under `deploy/secrets/` (gitignored) with high-entropy non-placeholder values (`postgres_password`, `redis_password`, `secret_key`, `jwt_secret`, `payment_key_id`, `payment_secret`, `payment_webhook_secret`), distinct DB vs Redis credentials.
- Verify `backend/docker/staging_entrypoint.py` + `staging_secrets.py` reject missing/placeholder secrets and never print raw values to container stdout/stderr or `docker inspect`.
- Verify `api` `/api/health` (`200 OK`) and `worker` healthcheck (`backend.docker.worker_healthcheck` exits `0` without logging `REDIS_URL`).

### W17.3-D — Persistence, Broker Recovery & Alert Deduplication
- Verify PostgreSQL (`staging-pg`) and Redis AOF (`staging-redis`) persistence across `docker compose restart`.
- Simulate Redis restart while Celery worker is running: verify safe connection failure (`broker_connection_retry_on_startup=False`), clean recovery on reconnect, and no duplicate candidate side effects.
- Design/implement **Redis-backed operational alert deduplication** (`backend/app/services/operational_alerts.py`) so multi-worker `api` + `worker` processes share alert suppression windows instead of process-local memory dicts.

### W17.3-E — ClamAV Malware Scanning Runtime Validation
- Boot `clamav/clamav:1.4` (`start_period: 180s`), wait for `healthy` (`clamdcheck`).
- Run EICAR standard test payload upload against API resume endpoint → verify **422/400 rejection** with zero disk persistence and operational alert logged without secrets.
- Run clean PDF/DOCX resume upload → verify acceptance & storage under `10001:10001`.

### W17.3-F — Resource Limits, Restart Policies & Edge / TLS Planning
- Add explicit CPU/memory `mem_limit` / `cpus` (or `deploy.resources.limits`) and restart policies (`unless-stopped`) to `docker-compose.staging.yml`.
- Audit `scripts/nginx/staging.prepared.conf` & `scripts/nginx/applyxai-edge.prepared.conf`: validate `127.0.0.1:8088:80` loopback HTTP proxy behavior, plan local self-signed TLS termination test (no public exposure, no DNS/ACME changes without owner approval), verify `TRUSTED_PROXY_IPS` & `X-Forwarded-Host` protections.
- Verify `pg_dump` / `pg_restore` backup & restore dry-run procedure against local staging volume before any hosted staging provisioning.

---

## 3. Affected Files (Planned — Not Yet Modified)

| File | Planned Phase 17.3 Scope |
|---|---|
| `docker-compose.staging.yml` | Image digest pinning (`@sha256:...`), `read_only: true` + `tmpfs: [/tmp]` evaluation, resource limits |
| `backend/Dockerfile.staging` | `requirements.lock` pinning once audited |
| `backend/app/services/operational_alerts.py` | Optional Redis-backed cross-worker alert deduplication key |
| `scripts/nginx/staging.prepared.conf` | TLS-termination readiness test profile (local loopback only) |
| `backend/tests/test_staging_container_config.py` | Runtime container & ClamAV EICAR / non-root / RO-fs assertions |

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| ClamAV database download (`~300+ MB` + `~1 GB` RAM in container) exceeds 16 GB host memory during simultaneous tests | Validate `clamav` container resource limits (`mem_limit`), start `applyxai-staging` alone (`applyxainew-dev` stopped during staging runtime smoke), monitor `docker stats` |
| Read-only rootfs breaks Python `__pycache__`, Playwright temp dirs, or PyMuPDF temp files | Keep `PYTHONDONTWRITEBYTECODE=1`, mount `tmpfs: /tmp` with `noexec,nosuid,size=256m`, keep `STORAGE_DIR=/app/storage` and beat schedule `-s /app/runtime/celerybeat-schedule` |
| Hosted staging / public exposure triggered prematurely | Strictly prohibit hosted deployment, real DNS/ACME updates, real payment keys, or enabling `PLAYWRIGHT_RUNTIME_ENABLED` / `JOB_DISCOVERY_ENABLED` / `ENABLE_MONETIZATION_CHECKOUT_V2` |

---

## 5. Planned Verification Commands & Acceptance Gates

```powershell
# 1. Dev PG & Redis parity
$env:TEST_POSTGRES_URL = "postgresql+psycopg://applyxainew_test:<pw>@127.0.0.1:5435/applyxainew_test"
.\venv\Scripts\python.exe -m pytest backend/tests/test_migrations.py backend/tests/test_statement_timeout.py -v

# 2. Staging Compose validation + runtime boot
$env:REQUIRE_DOCKER_VALIDATION = "1"
.\venv\Scripts\python.exe -m pytest backend/tests/test_staging_container_config.py -v
docker compose -f docker-compose.staging.yml up -d --build
docker compose -f docker-compose.staging.yml ps
```

### Exit Gates Required for Phase 17.3 Sign-Off (Phase 16.4 Runtime Closure)
1. `applyxainew-dev` PG (`0001`–`0052`) and Redis (`applyxai.health_ping`) green with `0` skips.
2. `applyxai-staging` all 6 services (`storage-init`, `postgres`, `redis`, `clamav`, `api`, `worker`, `nginx`) build and reach expected healthy/completed states.
3. Non-root `10001:10001`, `cap_drop: [ALL]`, read-only rootfs compatibility, secret-file injection (`0` env/log leaks), ClamAV EICAR reject + clean accept, broker restart recovery, and backup/restore verified.
4. Full backend, engine, frontend, desktop, and E2E suites remain green with `0` failures and `0` `Applyxaipro` interference.

---

## 6. Owner Action Register (Pre-Phase-17.3)

| ID | Owner Action | Required Before |
|---|---|---|
| O-17.3-01 | Reboot into HP BIOS (`K51 v01.80`) and enable Intel VT-x (`Virtualization Enabled In Firmware: Yes`) | Any Docker / WSL2 command |
| O-17.3-02 | Run `wsl --update` in elevated Administrator PowerShell; verify `wsl --status` exits `0` | Docker Engine start |
| O-17.3-03 | Set Docker Desktop **Disk image location** to **`D:\Docker\data`**, apply & restart, verify `docker run --rm hello-world` | Container provisioning |
| O-17.3-04 | Approve Phase 17.3 start after reviewing Phase 17.2 closure reports | Phase 17.3 execution |
