# Phase 15.1 — Alerting

`backend/app/services/operational_alerts.py` stores alerts in the API process.

Each event has a code, severity, message, correlation id, timestamp, and delivery attempts. The same code inside 60 seconds is stored with `suppressed` true and is not delivered again. `ALERT_WEBHOOK_URL` empty records `external_delivery_not_configured`. A webhook that fails is recorded and does not raise. Messages are truncated to 300 characters. The tests assert the process secret is not in the stored event.

`GET /api/health` emits `database_unavailable` when `SELECT 1` fails. The response is still HTTP 503.

External delivery is **BLOCKED**. No webhook URL was supplied, and no third-party alert vendor was added. Certificate expiry, disk, queue depth, and backup failure are event codes the sink can accept. Nothing in this phase polls those sources on a schedule.
