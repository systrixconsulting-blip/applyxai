# Phase 16 — Execution reliability

The Phase 13 orchestrator remains the only execution state machine. No queue was added. LinkedIn and Naukri stay rejected and blocked. No employer site was opened. Simulated confirmation is not `submitted`.

Validated by the existing suite, which must exit 0 for this phase:

- One winner for concurrent claims.
- An expired lease cannot record confirmation.
- Cancellation before navigation is a clean cancel. Cancellation after navigation is `outcome_uncertain`.
- Revocation blocks a later resume.
- Confirmation and cancellation cannot both win.
- `PLAYWRIGHT_RUNTIME_ENABLED` and `BROWSER_WORKERS_ENABLED` false means claim returns no work.

Not validated:

- Killing the developer Redis on port 6379.
- Killing a worker process on a staging host.
- A browser crash after navigation on hosted infrastructure.

Those steps need an isolated broker. The developer Redis was left running.
