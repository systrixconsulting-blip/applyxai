# Phase 15 — Worker reliability

No second queue was added. Celery remains `backend/app/worker.py`. Beat still schedules `applyxai.recover_browser_executions` and job discovery. Both return without claiming work while `BROWSER_WORKERS_ENABLED` and `JOB_DISCOVERY_ENABLED` are false.

Playwright `claim_next` returns no work while `PLAYWRIGHT_RUNTIME_ENABLED` is false. The Phase 8 browser queue returns no work while `BROWSER_WORKERS_ENABLED` is false. `create_execution` still rejects a direct submission action. The orchestrator calls `assert_executable` before mock dispatch. Real destination adapters raise `DESTINATION_BLOCKED`.

Existing tests, re-run in the full backend suite for this phase, cover:

- A disabled runtime does not claim.
- An expired lease cannot record confirmation.
- Concurrent claims have one owner.
- Cancellation before navigation is a clean cancel. Cancellation after navigation is `outcome_uncertain` and is not `submitted`.
- Revocation blocks a later resume.
- Confirmation and cancellation cannot both win.
- A worker process can complete one local mock. The result is simulated confirmation, not employer submission.

A crash before navigation can be recovered by the existing lease policy when the browser-worker flag is later enabled. A crash after navigation stays uncertain and is not retried into `submitted`. Automatic retry of an uncertain external outcome is `REVIEW_REQUIRED`. Those flags were not enabled in the running application.

Redis and database interruption were not induced against a live worker process in this phase. The application fail-closed path is the production startup probe, which refuses to start when PostgreSQL or Redis is unavailable. That is not a substitute for a chaos test on a staging host. Staging host tests are blocked and recorded in `PHASE15_STAGING_VALIDATION.md`.
