# Phase 13.1 — Audit trail, cancellation and regression closure

**Status:** IMPLEMENTED AND VALIDATED
**Production readiness:** Not production-ready. No employer site was contacted. Phase 14 was not started.

## 1. Initial architecture findings

The inspection is in `docs/PHASE13_1_CLOSURE_ARCHITECTURE_AUDIT.md`. Phase 13 remains the only execution state machine. This phase did not add a queue, an adapter, or a second transition service.

`ApplicationExecutionEvent` already stored request id, attempt id, actor user id, `from_status`, `to_status`, reason, correlation id, and timestamp. Queued cancellation wrote that event after the status update, so `from_status` was read as `cancelled`. Revocation of a consumed authorization did not call the shared cancellation service. Simulated confirmation and cancellation could overlap because they were not one conditional status update.

## 2. Event history implementation

`from_status` and `to_status` remain the previous and new status. `_transit` still writes the event in the same session transaction before it changes the in-memory status. SQL status updates now pass the status captured before the update.

Migration `0051` adds `actor_type` and `worker_name` to the existing event table, both empty by default. Historical rows stay. No application route updates or deletes execution events. Event reasons stay short status labels. Passwords, tokens, OTP values, resume text, and answers are not written there.

## 3. Migration details

`0051` revises `0050`. On disposable PostgreSQL 18, port 5433:

- Upgrade `0050` to `0051` succeeded.
- Downgrade to `0050` removed `actor_type` and `worker_name` and left `from_status` and `to_status`.
- Execution events stayed at 4 before and after the downgrade. Jobs stayed at 11, including the title `Keep me`.
- Upgrade to `0051` was run again. The cluster was stopped. Port 5432 was not used.

The development SQLite database is at `0051` and was not downgraded. The disposable cluster was missing `pg_notify` and other empty runtime directories; those empty directories were recreated so the existing data directory could start. Table data was not rebuilt.

## 4. Cancellation service behavior

Candidate, assigned internal-agent, and super-admin cancellation all call `_apply_cancellation`. A queued or pre-navigation request is cancelled by a conditional update that also clears the lease and closes a browser context if one exists. After navigation, execution, resume, or human intervention, the same update sets `outcome_uncertain` only when `simulated_confirmation` is still false, closes open interventions, and does not report a clean cancel. An already simulated or submitted request is left unchanged. A second cancel of a cancelled request does not write another transition.

## 5. Revocation behavior

`revoke_authorization` marks an awaiting, authorized, or consumed authorization as `revoked` and then uses `_apply_cancellation`. A queued or claimed request becomes `cancelled`. A navigating request or an open human intervention becomes `outcome_uncertain`, the intervention is closed, and resume is rejected.

## 6. Candidate cancellation results

`backend/tests/test_execution_cancellation.py` covers queued cancel, claimed cancel, cancel after navigation, a second cancel, and a different candidate receiving not found. The queued event records `from_status=queued` and `to_status=cancelled`. Claimed cancel clears the lease. A worker completion after that cancel raises `LEASE_LOST` and does not set simulated confirmation. Cancel after navigation ends `outcome_uncertain`.

## 7. Internal Agent cancellation results

An assigned agent cancels the queued request. The event actor type is `internal_agent`. An unassigned agent is denied with 403.

## 8. Super Admin cancellation results

A super admin who is not the candidate and has no assignment can cancel. The event actor type is `super_admin`. The admin monitor shows Cancelled separately from Simulated and Employer confirmed.

## 9. Human intervention cancellation results

Revocation during a synthetic intervention closes the open intervention, sets `outcome_uncertain`, leaves simulated confirmation false, and rejects resume.

## 10. PostgreSQL race test results

Independent sessions on the disposable database, using the same conditional predicates as the service:

- Six concurrent claim-versus-revoke races: claim committed 6 times and revoke committed 0 times. The row was never both claimed and cancelled, and simulated confirmation stayed false.
- Six concurrent confirmation-versus-cancel races: confirmation committed 6 times and cancel committed 0 times. `simulated_confirmation` and `outcome_uncertain` were never both true. Inconsistent outcomes: 0.
- With the cancel transaction holding `FOR UPDATE` first: cancel row count 1, claim row count 0, authorization update row count 1, final status `cancelled`, simulated false.
- With cancel holding the executing row first: cancel row count 1, confirmation row count 0, final status `outcome_uncertain`, simulated false, uncertain true.
- The temporary rows were deleted and the borrowed request and authorization were restored. Claimed rows remained 2. Events remained 4. Jobs remained 11.

## 11. Stale worker rejection

After cancellation had cleared the live executing lease, the confirmation update matched 0 rows. The service test also raises `LEASE_LOST` when the worker named on the old lease calls execute after cancel.

## 12. Historical event preservation

The 4 PostgreSQL execution events remained through upgrade and downgrade. New columns default to empty strings, so older rows did not need to be rewritten.

## 13. Full regression test results

| Suite | Command | Passed | Failed | Skipped | Exit |
| --- | --- | --- | --- | --- | --- |
| Phase 8 browser | `pytest backend/tests/test_browser_executions.py -q --tb=line` | 6 | 0 | 0 | 0 |
| Phase 9.1 discovery security | `pytest backend/tests/test_discovery_hardening.py -q --tb=line` | 8 | 0 | 0 | 0 |
| Phase 9 discovery | `pytest backend/tests/test_job_discovery.py -q --tb=line` | 6 | 0 | 0 | 0 |
| Phase 10 preparation | `pytest backend/tests/test_application_preparation.py -q --tb=line` | 11 | 0 | 0 | 0 |
| Phase 11 and 13 execution | `pytest backend/tests/test_application_execution.py -q --tb=line` | 8 | 0 | 0 | 0 |
| Phase 12 Playwright | `pytest backend/tests/test_playwright_runtime.py -q --tb=line` | 9 | 0 | 0 | 0 |
| Phase 13.1 cancellation | `pytest backend/tests/test_execution_cancellation.py -q --tb=line` | 7 | 0 | 0 | 0 |

## 14. Frontend verification

`npm run typecheck` and `npm run build` both completed with exit code 0. There is no separate execution component test.

The candidate execution list can cancel a pre-navigation request and shows each event as previous status, new status, reason, and actor type. The assigned-agent list can cancel through the staff endpoint and shows simulated or uncertain state. The super-admin monitor, checked in the browser while signed in as the local phase-10.3 admin, showed Simulated 1, Employer confirmed 0, Cancelled 0, Uncertain 0, Playwright runtime off, and browser workers off. The signed-in admin is redirected away from the candidate execution route, so that page was not clicked in this session.

## 15. Security verification

A different candidate cannot cancel another candidate's execution. An unassigned agent cannot cancel. Agents have no authorization-grant or revocation-override path. Request status changes go through the server transition checks or the conditional cancellation update. No ordinary API edits historical events. Stale workers cannot record a simulated result after cancellation. Evidence and the admin monitor do not include credentials or answers. Simulated confirmation is counted separately from employer-confirmed `submitted` rows.

## 16. Feature flag states

All remain false: `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`.

## 17. Remaining limitations

Browser capacity is still one context, and this phase did not repeat the Phase 13 timing run. The PostgreSQL races used the service predicates directly in two sessions; they did not launch Chromium. The candidate and internal-agent pages were verified by tests, typecheck, and build. The live browser session was the super admin.

## 18. Production blockers

- Real employer submission is not implemented.
- LinkedIn and Naukri automation are not implemented.
- Playwright runtime and browser workers stay disabled.
- `submitted` is still reserved for a future employer confirmation and is not written by mock execution.
- Phase 14 was not started.
