# Phase 17.2 — Infrastructure Parity, WSL2, Docker & Cross-Project Isolation

**Execution Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp` (Phase 17.1 closure commit `5952f727cf04c89b3d2ec80ac44581a1bae9f8d8`)
**Release Version:** `1.2.22` · **Alembic Head:** `0052` · **Monetization Phase 2:** **NO-GO**
**Status:** **PARTIAL / BLOCKED ON HARDWARE VIRTUALIZATION & WSL2 KERNEL**

---

## 1. WSL2 & Docker Engine Diagnostics (`M17.2-A`)

| Check / Command | Observed Output / Result | Status |
|---|---|---|
| `IS_ELEVATED_ADMIN` | `False` (non-elevated developer shell) | Observed |
| Processor / BIOS | `Intel(R) Core(TM) i7-3770 CPU @ 3.40GHz`, HP K51 BIOS v01.80 | Observed |
| `HypervisorPresent` (CIM `Win32_ComputerSystem`) | **`False`** | **BLOCKER** |
| `VirtualizationFirmwareEnabled` (`Win32_Processor`) | **`False`** (`SLAT: True`, `VMMonitorModeExtensions: True`) | **BLOCKER** |
| `systeminfo` Hyper-V summary | `Virtualization Enabled In Firmware: No` | **BLOCKER** |
| `wsl --status` | Exit `-444`: `The WSL 2 kernel file is not found. To update or restore the kernel please run 'wsl --update'.` | **BLOCKER** |
| `wsl --list --verbose` | Exit `-1`: `Windows Subsystem for Linux has no installed distributions.` | **BLOCKER** |
| `docker --version` | `Docker version 29.10.1, build ...` | Installed |
| `docker compose version` | `Docker Compose version v5.8.1` | Installed |
| Docker Desktop processes | Running UI processes (`4472, 10340, 12928, 13056, 14396, 15060, 15248, 15256`) | Running |
| Windows service `com.docker.service` | `Stopped` | Stopped |
| Windows service `vmms` / `LxssManager` | `Running` / `Running` | Running |
| `docker info` / `docker version` server | Exit `1`: `Error response from daemon: Docker Desktop is unable to start` | **BLOCKER** |
| `docker run --rm hello-world` / `docker system df` | Not runnable while Docker Engine cannot start | **BLOCKED** |

### Root Cause Analysis
Docker Desktop and Docker Compose v5.8.1 are installed, but the Docker Linux Engine cannot boot on this workstation because:
1. Intel VT-x hardware virtualization is disabled in motherboard BIOS (`Virtualization Enabled In Firmware: No`), which cannot be changed from software/PowerShell.
2. The WSL2 Linux kernel file is missing (`wsl --status` exit `-444`), requiring an elevated Administrator `wsl --update` after BIOS virtualization is enabled.

Per Section 9 safety policy, privileged operations were **not** retried repeatedly, and live container startup was halted cleanly at this blocker.

---

## 2. Host Storage & Docker Disk Relocation (`D:\Docker\data`)

| Storage Target | Before Phase 17.2 | After Phase 17.2 | Notes |
|---|---|---|---|
| `C:` free space | `~155.4 GB` free | `144.08 GB` free | Unrelated OS/repo activity; Playwright cache moved off `C:` to `D:` |
| `D:` free space | `~3,685.9 GiB` (`~3.96 TB` decimal) | `3,684.45 GiB` free | `1,456.4 MB` used on `D:\Playwright\applyxainew` |
| System RAM | `17,119,080,448` B (`~16.0 GiB`, `~7.44 GiB` available) | Same | Adequate for `applyxainew-dev` Postgres + Redis |
| `D:\Docker\data` | Absent (`False`) | Absent (`False`) | Docker `settings-store.json` uses `"EngineTypeWindows": "wsl2"` with no custom disk path yet |

### Required Owner Relocation Steps (Supported Docker Desktop Mechanism)
Once BIOS Intel VT-x and `wsl --update` complete:
1. Create `D:\Docker\data`.
2. Open **Docker Desktop → Settings → Resources → Advanced → Disk image location**.
3. Click **Browse**, select **`D:\Docker\data`**, and click **Apply & restart** (Docker Desktop migrates its `ext4.vhdx` / `docker_data.vhdx` safely without manual file copying).
4. Verify `docker info` exits `0` (`OSType: linux`) and `docker run --rm hello-world` succeeds.

---

## 3. Cross-Project Port & Resource Isolation (`M17.2-B`)

| Service / Resource | `Applyxaipro` (Protected — Untouched) | `ApplyX AI` (`applyxainew-dev`) | Verified Host Binding / Status |
|---|---|---|---|
| PostgreSQL | `5434` (reserved) | **`127.0.0.1:5435 -> 5432`** | Free on host; loopback-only |
| Redis | `6379` (reserved) | **`127.0.0.1:6380 -> 6379`** | Free on host; loopback-only |
| Backend API | `8000` (reserved) | **`127.0.0.1:8010`** | Live dev API (`PID 20436`, untouched) |
| Frontend Vite | Existing config | **`127.0.0.1:5173`** | Live dev Vite (`PID 8252`, untouched) |
| Ephemeral E2E ports (stopped after test) | — | `127.0.0.1:18011`, `127.0.0.1:15173` | Torn down cleanly after E2E |
| Docker Compose project | Untouched | `applyxainew-dev` | `docker-compose.dev.yml` |
| Docker network | Untouched | `applyxainew-dev-network` | Bridge, non-default |
| Docker named volumes | Untouched | `applyxainew-dev-postgres-data`, `applyxainew-dev-redis-data` | Dedicated named volumes |

No global `docker prune`, `network prune`, or `volume prune` was executed.

---

## 4. Isolated Dev Infrastructure Provisioned on Disk (`M17.2-C`)

| Artifact | Purpose | Validation Status |
|---|---|---|
| `docker-compose.dev.yml` | Project `applyxainew-dev`: `postgres:16.11-alpine` (`applyxainew-dev-postgres` on `127.0.0.1:5435`), `redis:7.4.2-alpine` (`applyxainew-dev-redis` on `127.0.0.1:6380`), `no-new-privileges:true`, healthchecks, dedicated network & volumes | `docker compose -f docker-compose.dev.yml --env-file .env.dev.example config --quiet` **PASSED** (`exit 0`) |
| `backend/docker/dev-postgres-init.sh` | LF-only init script creating least-privilege `applyxainew_test` role (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT`) and `applyxainew_test` DB isolated from `applyxainew_dev`; rejects placeholder passwords | LF verified (`1,409` B, `HAS_CR: False`); live container boot deferred to VT-x/WSL2 repair |
| `.env.dev.example` | Committed placeholder-only template (`REPLACE_WITH_*`); keeps `.env` and `storage/applyxai.db` untouched | Verified zero real credentials |

### Startup & Shutdown Commands (Post-VT-x/WSL2 Remediation)
```powershell
cd D:\xampp\htdocs\applyxainew
Copy-Item .env.dev.example .env.dev   # replace REPLACE_WITH_* with distinct local passwords
docker compose -f docker-compose.dev.yml --env-file .env.dev up -d
docker compose -f docker-compose.dev.yml --env-file .env.dev ps
# Stop cleanly (preserves persistent volumes):
docker compose -f docker-compose.dev.yml --env-file .env.dev down
```

### Container / Image Digest Status
`postgres:16.11-alpine` and `redis:7.4.2-alpine` match `docker-compose.staging.yml` tags. Live image pull, container startup, persistence across container restart, and immutable `sha256` digest capture remain **blocked** until Docker Engine boots (tracked in `docs/planning/PHASE17_3_EXECUTION_PLAN.md`).
