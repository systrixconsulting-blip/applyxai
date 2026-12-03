# Phase 13 — Unified execution orchestration audit

**Status:** IMPLEMENTED AND VALIDATED
**Production readiness:** Not production-ready. No employer site was contacted. Phase 14 was not started.

## Initial architecture audit

The inspection is in `docs/PHASE13_UNIFIED_EXECUTION_ARCHITECTURE_AUDIT.md`. Phase 11 owned authorization, requests, attempts, events, and idempotency, but `run_mock` could mark a synthetic run `submitted`. Phase 12 owned Playwright, leases, and a second success policy that stopped at simulated confirmation. Phase 8 `browser_executions` remained a separate queue behind `BROWSER_WORKERS_ENABLED`.

## Old execution path inventory

- `run_mock` no longer walks its own lifecycle. It calls `execution_orchestrator.dispatch`.
- `playwright_worker_service.execute` and `resume` call the same orchestrator. The previous worker-local transition helpers were removed.
- `browser_execution_service.create_execution` rejects `application_submission` and `submit_application`. `claim_next` still returns nothing while `BROWSER_WORKERS_ENABLED` is false.
- A historical development row whose confirmation began with `mock-` was reclassified by migration `0050` from `submitted` to `submission_pending_confirmation` with `simulated_confirmation`. The admin monitor now shows Simulated 1 and Employer confirmed 0.

## Unified architecture

Candidate authorization stays in the Phase 11 service. `execution_orchestrator` is the only component that applies execution transitions for mock and Playwright work. Adapters return an `AdapterResult`. The orchestrator records the state. A browser body cannot set `submitted`.

`submitted` remains the employer-confirmed state and is reached only from `submission_pending_confirmation`. This phase does not make that transition.

## State machine

Compatible Phase 11 states remain. Added server-controlled states: `browser_starting`, `context_created`, `navigating`, `executing`, `resuming`, `outcome_uncertain`, `worker_lost`. Each transition is checked against `TRANSITIONS` and writes an event with the new status, actor when present, reason, request, attempt, and timestamp. The event row stores the new status; the previous status is the request status before `_transit`.

Success on the local mock destination sets `simulated_confirmation`, a `simulated:` reference, evidence kind `simulated_confirmation`, and status `submission_pending_confirmation`. A missing confirmation sets `outcome_uncertain` and does not set the simulated flag. A later `run_mock` on that row raises `REVIEW_REQUIRED`.

## Authorization integration

Enqueue still requires the Phase 11 candidate authorization. Before mock or browser progress, the orchestrator calls `authorization_allows`, which rejects cancellation, revoked or expired authorization, a version or resume or job or destination mismatch, a non-mock host, and an existing `submitted` row for the same candidate and job. The worker does not grant authorization, change approvals, or extend expiry.

## Queue and lease design

The queue is `application_execution_requests`. Phase 12 lease columns are unchanged. Claiming is a conditional update from `queued` with an empty lease owner. Heartbeats extend the lease only for the current owner and an in-progress status. Recovery requeues an unexpired-navigation claim when attempts remain, and otherwise records `worker_lost` or `outcome_uncertain` when navigation already happened. No second queue table was added.

## Worker integration

The Playwright worker launches Chromium, opens one context per execution, navigates only to a loopback mock URL, and returns evidence. The orchestrator then walks the state machine and closes the context when the attempt finishes. Screenshots stay disabled.

## Destination adapter

`describe_destination` reports a destination executable only for `mock.applyxai.test` with capability `authorized_browser` and `mock_only`. LinkedIn and Naukri stay blocked. Unknown and public hosts are not navigated. Playwright navigation uses the loopback allow-list and does not open `job.job_url`.

## Idempotency results

The existing Phase 11 idempotency key and the partial unique index `uq_execution_active_preparation` still reject a second active request for one preparation. `0050` rebuilds that index so the new in-progress statuses count as active. A repeated run after an uncertain or simulated result raises `REVIEW_REQUIRED`.

## Cancellation and revocation results

`_apply_cancellation` is the shared path for the candidate, an assigned internal agent, and a super admin. A queued request becomes `cancelled`. A request still before navigation records `cancel_requested` and closes any context. After navigation, executing, resume, or human intervention, cancellation sets `outcome_uncertain` and does not report a clean cancel. `test_cancel_after_progress_is_uncertain` covers the candidate path.

## Human intervention results

A synthetic challenge opens one intervention record with `stores_otp: false`. Resume is rejected while that intervention is open. Resolution requires `human_confirmed`, ignores any resolution text containing `otp`, and revalidates authorization before continuing. The mock intervention test ends in simulated confirmation, not `submitted`.

## Evidence security

Evidence stores a short kind and reference. The reference used here is the simulated confirmation id. Credentials, tokens, resume text, storage paths, and screenshots are not written. The admin execution monitor states that it shows counts only.

## PostgreSQL migration results

Migration `0050` replaces `ck_execution_request_status` and rebuilds `uq_execution_active_preparation`. On the disposable PostgreSQL 18 cluster (port 5433):

- Upgrade `0049` to `0050` succeeded.
- Downgrade back to `0049` succeeded. Jobs remained 11. The row titled `Keep me` remained. Two previously claimed execution rows remained claimed.
- On `0049`, setting a status of `browser_starting` was rejected by the check constraint. The transaction aborted, so the row was not left in that status.
- Upgrade to `0050` was run again and succeeded.
- Two concurrent conditional claims of one queued row produced row counts 1 and 0. The winner was `pg13-a`. `simulated_confirmation` stayed false.
- After the lease was expired and the status was `executing`, the confirmation update matched 0 rows. The row was not marked simulated.
- The temporary row was deleted and the borrowed source row was restored to `claimed`.
- The cluster was stopped. Port 5432 was not used.

The development SQLite database was upgraded to `0050` and was not downgraded. Its one historical `mock-` confirmation is now simulated, not employer-confirmed.

## Concurrency tests

SQLite tests: one of two concurrent execution requests commits; the other is `DUPLICATE_EXECUTION`. Playwright claim tests: two workers, one owner. PostgreSQL: two claim updates, one owner, as recorded above.

## Crash recovery tests

An expired lease cannot record confirmation (`LEASE_LOST`), and recovery returns that claim to `queued` when navigation has not been recorded. Recovery after a recorded navigation sets `outcome_uncertain` instead of a simulated confirmation. Browser context close is called on completion, failure, and cancellation.

## Performance measurements

Measured on this machine only:

- PostgreSQL conditional claim window for two racers: about 40 ms. Individual updates were about 1 ms and 39 ms.
- Chromium launch: 514 ms. One context on that already-running browser: 6 ms. Browser reported: Chromium 159.0.8154.6.
- Configured limits are one browser and one context per worker. Concurrent browser runs of 2, 5, and 10 were not executed. No larger capacity is claimed.
- Memory and CPU were not remeasured in this phase.

## Frontend test results

`npm run typecheck` passed. The admin Execution monitor at `/admin/executions`, signed in as the local phase-10.3 admin, shows separate Simulated and Employer confirmed counts. After the historical reclassification the page showed Simulated 1, Employer confirmed 0, Playwright runtime off, and browser workers off. The destination list still shows `linkedin.com` and `naukri.com` blocked, and `mock.applyxai.test` as the only authorized mock destination.

## Feature flag states

Defaults remain false: `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`. Tests enable the Playwright runtime only inside the test process. `.env` does not turn these flags on.

## Tests

`backend/tests/test_application_execution.py` and `backend/tests/test_playwright_runtime.py`: 17 passed.

## Remaining production blockers

- Real employer submission is not implemented and must stay disabled.
- LinkedIn and Naukri automation are not implemented.
- `PLAYWRIGHT_RUNTIME_ENABLED` and `BROWSER_WORKERS_ENABLED` are false.
- Browser capacity is one context on this host and was not load-tested beyond that.
- `submitted` is reserved for a future confirmed employer result and has no production writer.
- Screenshots, traces, and external destination adapters are out of scope.
- Phase 14 was not started.
