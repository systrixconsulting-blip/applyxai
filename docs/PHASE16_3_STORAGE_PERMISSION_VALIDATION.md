# Phase 16.3 — Storage permission validation

| Path | Intended access | Runtime proof |
| --- | --- | --- |
| `/app/backend` | Root-owned image files. The app uid is not given write permission in the Dockerfile | NOT RUN |
| `/app/storage` | Uploads and the alert log. Mode `750`, uid 10001, named volume. Not served by the staging Nginx config, which returns 404 for `/` | NOT RUN |
| `/app/runtime` | Celery beat schedule only. Mode `750`, uid 10001 | NOT RUN |
| Logs | Process stdout. No world-writable log file is configured | NOT RUN |
| `/tmp` | Image default. Redis writes its config there mode `0600` via umask `077` | NOT RUN |
| Backup storage | Not mounted. The app cannot write a backup volume that is not defined | NOT RUN |

`storage-init` chowns the two named volumes before the API and worker start. A restart keeps named volumes. That restart was not performed.

No backup was created and no restore was run. This phase does not claim a backup.
