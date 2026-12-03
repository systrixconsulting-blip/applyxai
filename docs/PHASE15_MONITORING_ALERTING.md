# Phase 15 — Monitoring and alerting

Current signals:

| Signal | Where | Secret exposure |
| --- | --- | --- |
| API and database `SELECT 1` | `GET /api/health` | None |
| Configuration booleans and feature flags | `GET /api/admin/operations/diagnostics` | None. Admin and platform host only. |
| Simulated confirmation versus employer-confirmed submission | Admin execution monitor | Counts only. Simulated is not counted as `submitted`. |
| Worker and browser flags | Diagnostic booleans | Flags stay false. |

The diagnostic includes database-is-PostgreSQL, Redis configured, cookie security, explicit CORS, encryption readiness, previous-key presence, ClamAV host presence, and `malware_scanning_operational: false`.

Not yet wired to an external alerter: queue depth, lease expiry, browser crash, disk capacity, certificate expiry, and backup success. Those remain production blockers. Certificate expiry cannot be monitored until a certificate is installed. That step is blocked in this phase.

Logs must not include passwords, OTP values, provider tokens, or Fernet plaintext. Decrypt failure logs a fixed warning and not the ciphertext. Request and execution identifiers already exist on execution events (`correlation_id`, `actor_type`, `worker_name`). A platform-wide structured log drain was not deployed.
