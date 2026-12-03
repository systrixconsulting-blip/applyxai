# Phase 16.4-S — Docker recovery verification

Verification only. No image was built. No Compose file was started. No image was pushed. No container, image, volume, or network was deleted or stopped. The VHDX files were not moved or resized. Protected flags were not changed.

## Decision

**BLOCKED.**

C: has 4.12 GB free. The rebuild threshold for this phase is 25–30 GB. The engine is healthy, and that does not override the disk threshold.

Proposed command, not executed:

```powershell
cd C:\xampp\htdocs\applyxainew
docker build --file backend/Dockerfile.staging --tag applyxai-staging-api:phase16.4 .
```

## Disk

| Drive | Label | Filesystem | Health | Size | Free |
| --- | --- | --- | --- | --- | --- |
| C: | BOOTCAMP | NTFS | Healthy | 222.14 GB | 4.12 GB |
| D: | New Volume | NTFS | Healthy | 104.72 GB | 20.83 GB |

`Get-PSDrive C,D` and `Get-Volume -DriveLetter C,D` both exited 0.

## Engine

| Check | Result | Exit |
| --- | --- | --- |
| `docker context show` | `desktop-linux` | 0 |
| `docker version` | Client 29.10.1. Server Docker Desktop 4.101.0, engine 29.10.1, linux/amd64 | 0 |
| `docker info` | Name `docker-desktop`, OS Docker Desktop, linux/x86_64, 12 CPUs, root `/var/lib/docker` | 0 |
| `wsl --list --verbose` | `docker-desktop` Running, WSL 2 | 0 |

Docker Desktop was not running at the previous check. It is running now, and the installed Desktop version is 4.101.0. This phase did not install that update.

## Docker storage

`docker system df` exited 0.

| Type | Total | Active | Size | Reclaimable |
| --- | --- | --- | --- | --- |
| Images | 17 | 12 | 10.68 GB | 1.398 GB |
| Containers | 17 | 8 | 181.6 MB | 176.3 MB |
| Local volumes | 12 | 12 | 463.9 MB | 0 B |
| Build cache | 35 | 0 | 2.444 GB | 2.051 GB |

`docker system df -v` exited 0. None of the listed images is named `applyxai-staging-api`. The tag `applyxai-staging-api:phase16.4` is absent. Build-cache rows were not assigned to ApplyX AI from size alone.

Data disks, read only:

| File | Size |
| --- | --- |
| `C:\Users\srajs\AppData\Local\Docker\wsl\disk\docker_data.vhdx` | 16.34 GB |
| `C:\Users\srajs\AppData\Local\Docker\wsl\main\ext4.vhdx` | 0.09 GB |

`settings-store.json` and `install-settings.json` do not contain a virtual-disk limit. The Docker Desktop settings screen was not opened, so that limit was not read from the UI and was not changed.

## Inventory

Containers from `docker ps -a` exit 0. These are other projects and were not modified:

- Running: `applyxaipro-api-1`, `applyxaipro-postgres-1`, `applyxaipro-redis-1`, `postiz-redis`, `trypost`, `trypost-pgsql`, `trypost-redis`, `leadgine-db-1`.
- Stopped or created: `careernexa-clamav`, `careernexa-postgres-1`, `careernexa-redis-1`, `temporal`, `temporal-postgresql`, `temporal-elasticsearch`, `temporal-ui`, `leadgine-postgres-1`, `leadgine-web`.

Images include `applyxaipro-api`, `clamav/clamav:stable`, `redis:7`, `postgres:16`, `redis:7-alpine`, `axllent/mailpit`, `postgres:15-alpine`, `postgres:16-alpine`, `ghcr.io/trypostit/trypost` (2.8 GB), `gosom/google-maps-scraper` (2.06 GB), `migrate/migrate`, `mcp/fetch`, `temporalio/auto-setup` (745 MB), `mcp/git`, `elasticsearch:7.17.27` (1.01 GB), `temporalio/ui`, and `postgres:15.2-alpine`.

Named volumes and their reported sizes: `applyxaipro_applyxaipro_pg` 50.76 MB, `applyxaipro_applyxaipro_redis` 266 B, `leadgine_saas_pgdata` 47.8 MB, `leadgine_leadgine_pgdev` 111.4 MB, `trypost_pgdata` 50.64 MB, `trypost_redisdata` 52.28 MB, `trypost_storage` 61 B. Six anonymous volumes are also present, from 0 B to 101.9 MB. They were not assigned to a project.

Networks: `applyxaipro_default`, `bridge`, `careernexa_default`, `host`, `leadgine_default`, `none`, `temporal-network`, `trypost_default`.

## I/O errors

This verification's engine commands exited 0. A search of the current Docker host logs found no new "not enough space" or `input/output error` line. The earlier export failure and the disk-full write under `%APPDATA%\Docker` remain the recorded incident. C: is still below the rebuild threshold.

## Flags

`JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, and `DESTINATION_INTEGRATIONS_ENABLED` are false in `backend/app/core/config.py` and in `docker-compose.staging.yml`.

## Files changed

`docs/audit/PHASE16_4_S_DOCKER_RECOVERY_VERIFICATION.md` only.

## Stage status

| Stage | Status |
| --- | --- |
| Windows disk | PASS as a measurement. Free space fails the rebuild gate |
| Docker engine | PASS |
| Docker storage inspection | PASS |
| Build readiness | BLOCKED |
| Image build | NOT RUN |
