# Phase 16.4-R — Docker storage recovery

No containers, images, volumes, or networks were removed. `docker system prune` was not run. The Docker VHDX was not deleted or resized. No image was built. No Compose stack was started. Protected feature flags were not changed and remain false in code and in `docker-compose.staging.yml`.

## Stage 0 — Safety: PASS

| Check | Result |
| --- | --- |
| Repository | `C:\xampp\htdocs\applyxainew` |
| Context | `desktop-linux` |
| `docker version` | Client 29.9.2. Server empty. Exit 1. `Docker Desktop is unable to start` |
| `docker info` | Not run. The engine did not respond |
| Image tag `applyxai-staging-api:phase16.4` | Not listed. The daemon cannot list images. The previous export failed before a tag was created |
| Development Compose | Not started |
| Resource inventory | Not refreshed. `docker ps`, `docker images`, `docker volume ls`, and `docker network ls` were not run against a dead engine |

WSL reports one distribution, `docker-desktop`, state Stopped, version 2.

## Stage 1 — Storage diagnosis: PASS

Measured now:

| Location | Size |
| --- | --- |
| Drive C: free | 5.09 GB (217.04 GB used) |
| Drive D: free | 23.12 GB |
| `C:\Users\srajs\AppData\Local\Docker\wsl\disk\docker_data.vhdx` | 15.84 GB. Last write 3 Dec 2026 11:57 |
| `C:\Users\srajs\AppData\Local\Docker\wsl\main\ext4.vhdx` | 0.09 GB |

`settings-store.json` does not contain a disk-size setting. The configured VHDX maximum was not found. `docker system df -v` was not run.

The backend log at `C:\Users\srajs\AppData\Local\Docker\log\host\com.docker.backend.exe.log` records, at 2026-12-03T06:26:07Z:

- `wsl.exe --unmount docker_data.vhdx` failed. The disk failed to detach: operation not permitted.
- A following write to `%APPDATA%\Docker\marlin\events\...` failed with `There is not enough space on the disk.`

That matches the earlier image-export error `input/output error` while creating a containerd temp directory, and the host error `ENOSPC`.

Cause: Windows drive C: ran out of space while Docker was exporting the image. That host failure stopped Docker Desktop. The log does not show a separate measurement of free space inside `docker_data.vhdx`, so virtual-disk exhaustion inside the guest is not established. Containerd corruption is not established. The startup failure is the result of that disk-full event. The daemon is still unable to start.

## Stage 2 — Recovery plan: PASS as a plan, no cleanup performed

| Class | What was found | Action |
| --- | --- | --- |
| ApplyX build artifacts | The tag `applyxai-staging-api:phase16.4` was never created. No ApplyX container, volume, or image was identified | Nothing to remove |
| ApplyX staging-only resources | None are proven to exist | Nothing removed |
| Other projects | Images and volumes were visible before the daemon stopped. Ownership was not re-listed | Protected. Not touched |
| Docker internal storage | `docker_data.vhdx` and `main\ext4.vhdx` | Not deleted, moved, or resized |

No safe automatic cleanup is available. Do not prune, and do not delete the VHDX.

Owner options that preserve other projects:

1. Free space on C: by removing Windows user files outside Docker. Leave the VHDX in place.
2. After Docker Desktop starts, use its own settings UI to move or enlarge the disk image. That is not a manual file delete.
3. Approve a later, named cleanup only if a future `docker system df` proves a specific ApplyX resource. That approval was not requested to be executed in this phase.

## Stage 3 — Docker recovery: NOT RUN

The owner has not freed space or approved a cleanup. Docker Desktop was not started. `docker-desktop` remains Stopped.

## Stage 4 — Image rebuild: NOT RUN

The build command was not run. There is no image ID or image size.

## Files changed

`docs/audit/PHASE16_4_R_DOCKER_STORAGE_RECOVERY.md` only.

## Remaining blocker

Drive C: has 5.09 GB free, Docker Desktop is stopped, and the engine does not start. Rebuild `applyxai-staging-api:phase16.4` only after the engine answers `docker version` with a server version and C: has room for the export. Runtime container checks, production deployment, and Phase 17 stay unauthorized.
