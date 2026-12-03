# Phase 13.1 — Closure architecture audit

**Status:** Inspection complete. The closure record is `docs/PHASE13_1_CLOSURE_AUDIT.md`.
**Production readiness:** Not assumed. Phase 14 is not started.

## What Phase 13 already provides

`execution_orchestrator` is the only execution state machine. `run_mock` and the Playwright worker call it. `ApplicationExecutionEvent` already stores `request_id`, `attempt_id`, `actor_user_id`, `from_status`, `to_status`, `reason`, `correlation_id`, and `created_at`. There is no API that updates or deletes those rows. `_transit` writes the event before it changes `row.status`, in the same session transaction.

Candidate, assigned-agent, and super-admin cancellation all call `_apply_cancellation`. Phase 8 `browser_executions` is not an application-submission queue.

## Gaps this phase closes

1. Queued cancellation updates the status with SQL, expires the row, and then writes the event. `from_status` is read after the update, so it is `cancelled` rather than `queued`. Previous status is not reliable on that path.
2. The event row has no actor type and no worker name. Those are added as two columns on the existing event table. `from_status` and `to_status` stay the previous and new status. No second event table.
3. Revocation of a consumed authorization does not mark the authorization revoked and, after claim, only sets `cancel_requested`. It does not use `_apply_cancellation`, so a claimed or navigating request is not closed the same way as a direct cancel.
4. Cancellation of a claimed request sets a flag and does not record a transition. A simulated-confirmation update matches `status = executing` and does not require `cancel_requested = false` or `simulated_confirmation = false`. A concurrent cancel that only flips the flag can leave both simulated confirmation and a later uncertain status.
5. Human-intervention cancellation does not close the intervention row.
6. Repeated cancellation of an already terminal request raises `INVALID_TRANSITION` instead of returning the current row.
7. Tests do not cover agent, admin, revocation races, or PostgreSQL sessions independently from SQLite.

## Changes that stay inside the current services

- `_event` takes an explicit previous status, actor type, and worker name, and still inserts one row in the caller's transaction.
- `_apply_cancellation` uses a conditional update so claim, cancel, and simulated confirmation cannot all commit a conflicting status.
- Simulated confirmation is one conditional update from `executing` to `submission_pending_confirmation` that also requires a live lease, `cancel_requested = false`, and `simulated_confirmation = false`.
- `revoke_authorization` marks an open or consumed authorization revoked and then calls `_apply_cancellation`.
- Migration `0051` adds `actor_type` and `worker_name` with empty defaults. Historical event rows stay. Upgrade and downgrade are proved on disposable PostgreSQL, not on port 5432.
- Frontend keeps the existing execution pages and shows the event history plus cancel actions that call the existing endpoints.

No new execution engine, queue, or destination adapter.
