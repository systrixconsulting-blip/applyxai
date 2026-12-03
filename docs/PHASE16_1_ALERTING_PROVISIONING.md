# Phase 16.1 — Alerting provisioning

External delivery is not configured. `ALERT_WEBHOOK_URL` is empty.

To enable it, set `ALERT_WEBHOOK_URL` to an HTTPS endpoint the owner controls. The URL is a secret because it can accept unauthenticated posts. The payload is code, severity, message, correlation id, and timestamp. It does not include a candidate id, resume, password, or signing key.

Delivery tries the webhook three times, each with a 3-second timeout. Failures are stored on the event and do not raise. The same code is suppressed for 60 seconds inside one process. That window is memory. A second API process, or a restart, can send the same code again. Before more than one API instance runs, move that window to Redis using the existing broker connection. Do not add a queue for alerts. This phase did not make that change, because staging is still one process and Redis isolation is not ready.

Records append to `operational-alerts.jsonl` under `STORAGE_DIR`. The file survives a restart. Dedupe does not.

A local receiver test is not external delivery.
