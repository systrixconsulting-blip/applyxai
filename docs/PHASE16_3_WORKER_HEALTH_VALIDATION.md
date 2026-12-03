# Phase 16.3 — Worker health validation

The worker health check is `python -m backend.docker.worker_healthcheck`. It does not enqueue a task. Compose sets interval 30s, timeout 12s, retries 3, and start period 40s.

The script scans `/proc` for a command line containing `celery` and `backend.app.worker`. It then runs `celery -A backend.app.worker inspect ping --timeout 5` with `REDIS_URL` loaded from the secret files. Standard output from Celery is discarded. The secret is not written to the health-check log.

| Condition | Exit | Docker status |
| --- | --- | --- |
| Worker command is present and ping returns 0 | 0 | healthy |
| Worker command is absent | 1 | unhealthy |
| Worker command is present and ping fails, including a missing secret | 2 | unhealthy |
| Ping exceeds the subprocess timeout | 2 | unhealthy |

Exit 1 and exit 2 are both unhealthy in Docker. The code and the stderr line distinguish a dead process from a broker or ping failure. Unit tests cover those branches with injected callables. A live healthy worker, a stopped container, and a real broker outage were **NOT RUN**. The check does not add a queue or a second worker service. The beat schedule path is `/app/runtime/celerybeat-schedule`.
