# Phase 16.4 — Image build and runtime UID audit

This continuation did not accept Phase 16.4. No image was published. No Compose stack was started. `docker-compose.yml` was not started. Other projects' containers were not stopped, removed, or connected to. Phase 17 was not started.

## Stage 0 — Safety baseline: PASS

| Check | Result |
| --- | --- |
| Repository | `C:\xampp\htdocs\applyxainew` |
| Context | `desktop-linux`. It was not switched |
| Client and engine | Both 29.9.2 before the build. `docker info` named the engine `docker-desktop`, OS Docker Desktop, Linux x86_64, 12 CPUs |
| Staging ports | `docker-compose.staging.yml` publishes only `127.0.0.1:8088:80`. PostgreSQL, Redis, and ClamAV have no host ports |
| Protected flags | Code defaults and the staging Compose environment are false for job discovery, browser workers, tenant enforcement, Playwright runtime, Playwright screenshots, and destination integrations |
| Credentials in the staging build | No build args. `.dockerignore` excludes `.env`, `.env.*`, and `deploy/secrets`. `deploy/secrets` contains only `README.md` |

Pre-existing containers belonged to other local projects, including Applyxaipro, CareerNexa, Trypost, Leadgine, and Postiz. They were recorded and not used. No ApplyX staging container or image existed before the build.

The working tree has 320 short-status lines. The development Compose diff is the comment that marks that file as development-only. New staging files are untracked.

## Stage 1 — Build configuration review: PASS

Compose builds `backend/Dockerfile.staging` with context `.`, the repository root. The reviewed image uses `python:3.12-slim`, creates uid/gid 10001, sets that user, and uses `python -m backend.docker.staging_entrypoint`. Writable paths in the image are `/app/storage` and `/app/runtime`, mode 750. There are no build arguments. Feature flags are not baked into the image.

The copied pip line installed from `/app/backend/requirements.txt` after `COPY` had placed every source file into `/app` by basename. `backend/requirements.txt` was not at that path. That is a staging Dockerfile defect, not an architecture change.

## Stage 2 — Image build: FAIL

Command:

`docker build --file backend/Dockerfile.staging --tag applyxai-staging-api:phase16.4 --pull .`

Exit 1. Pip reported `Could not open requirements file: backend/requirements.txt`.

`backend/Dockerfile.staging` was changed so the two requirements files are copied to distinct paths under `/tmp`, installed, and deleted. `backend/Dockerfile` was not changed.

Retry:

`docker build --file backend/Dockerfile.staging --tag applyxai-staging-api:phase16.4 .`

Pip completed, including the root-user pip warning during the build step. Export then failed:

`failed to create temp dir: mkdir /var/lib/desktop-containerd/daemon/tmpmounts/...: input/output error`

A second retry did not start. The shell returned `ENOSPC: no space left on device`. `docker images` then returned `Docker Desktop is unable to start`.

No image ID and no image size were produced. The tag `applyxai-staging-api:phase16.4` was not created. Nothing was pushed.

After the failure, drive C had 4.52 GB free and drive D had 23.12 GB free.

## Stage 3 — Runtime UID and secret injection: NOT RUN

No container was started. UID 10001, entrypoint behavior, secret files, and log redaction were not executed.

## Files changed

- `backend/Dockerfile.staging` — requirements are installed from distinct temporary paths.
- `.dockerignore` — keeps env files and `deploy/secrets` out of the build context.
- `docs/audit/PHASE16_4_IMAGE_BUILD_AND_UID_VALIDATION.md` — this report.

## Tests

| Command | Exit |
| --- | --- |
| First `docker build` with `--pull` | 1 |
| Second `docker build` | 1 |
| Third `docker build` | Not started. Host write returned ENOSPC |
| Container UID and secret checks | NOT RUN |
| Backend suite and frontend build | NOT RUN in this continuation |

## Remaining blockers

Docker Desktop is not running. Drive C does not have enough free space to export this image. Other projects' images and volumes were not deleted. After space is available, start Docker Desktop, confirm the context is still `desktop-linux`, and rebuild the same tag. Runtime UID validation stays blocked until that image exists.

Protected flags were not enabled.
