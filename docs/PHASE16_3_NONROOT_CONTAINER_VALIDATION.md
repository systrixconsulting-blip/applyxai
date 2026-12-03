# Phase 16.3 — Non-root container validation

The frontend has no image. `backend/Dockerfile` remains the development image and still has no `USER`. Staging uses `backend/Dockerfile.staging` only.

That file creates uid/gid 10001, named `applyxai`, and sets `USER 10001:10001`. The staging Compose API and worker set the same user and `cap_drop: ALL`. Neither service sets `privileged`. `no-new-privileges` remains set. The entrypoint calls `assert_unprivileged` and exits if the effective uid is 0. A unit test covers that refusal. The running container uid was **NOT RUN** because the Docker engine is not available, so this is not runtime proof.

`/app/storage` and `/app/runtime` are created mode `750` and owned by uid 10001. Application source copied earlier stays owned by root. A one-shot `storage-init` service, using `alpine:3.20` as root, chowns the named volumes and exits. The API and worker wait for it to complete. That chown was **NOT RUN**.

Read-only root filesystem was assessed and not enabled. Celery beat writes `/app/runtime/celerybeat-schedule`, and uploads write `/app/storage`. Those paths are volumes. A read-only root would also have to allow `/tmp` and the home directory, and that combination was not booted. Enabling it without a boot would be an untested break.

Image build, process uid, health response, directory access, upload write, and graceful shutdown were **NOT RUN**.
