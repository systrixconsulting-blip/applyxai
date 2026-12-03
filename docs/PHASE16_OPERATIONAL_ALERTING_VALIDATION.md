# Phase 16 — Operational alerting

**External delivery: BLOCKED.** `ALERT_WEBHOOK_URL` is empty. No vendor was configured.

Local behavior, tested:

- Events keep code, severity, a 300-character message, correlation id, timestamp, and attempt list.
- The same code inside 60 seconds is stored and not delivered again.
- A webhook is tried at most three times. A refused connection records three failures and does not raise.
- A local HTTP receiver on `127.0.0.1` accepted one event with HTTP 204. The body had the alert code and no candidate field. That receiver is not an external provider.
- Each event is appended to `operational-alerts.jsonl` under the configured storage directory. Tests use a temporary directory. The development `storage/` tree was not used for that test.
- A failed write is logged and does not escape to the caller.
- Dedupe state is still in memory. A process restart can deliver the same code again after startup. The file keeps the history.

`GET /api/health` still emits `database_unavailable` when `SELECT 1` fails.
