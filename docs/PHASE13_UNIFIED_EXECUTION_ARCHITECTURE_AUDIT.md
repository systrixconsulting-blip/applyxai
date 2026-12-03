# Phase 13 — Unified execution architecture audit

**Status:** Inspection complete. The implementation record is `docs/PHASE13_UNIFIED_EXECUTION_ORCHESTRATION_AUDIT.md`.
**Production readiness:** Not assumed.

## 1. Duplicate execution paths

Two paths can advance an `application_execution_requests` row:

- `application_execution_service.run_mock` claims the row, opens the Phase 8 in-process isolation dictionary, and on success sets status `submitted` with a `mock-` confirmation. It does not take a lease.
- `playwright_worker_service.execute` requires a Phase 12 lease, launches Chromium against loopback only, and on success sets `simulated_confirmation` with status `submission_pending_confirmation`. It does not set `submitted`.

Phase 8 `browser_executions.claim_next` is a third queue, gated by `BROWSER_WORKERS_ENABLED`. It does not select Phase 11 requests. It remains a separate browser-consent workflow and must not become an application submission path.

## 2. Duplicate state handling

Phase 11 request statuses stop at `running`, `human_intervention_required`, and `submission_pending_confirmation`. Browser milestones (`browser_starting`, `context_created`, `navigating`, `executing`, `resuming`) exist only as attempt status strings in the Playwright path. `outcome_uncertain` is a boolean, not a status. `worker_lost` is an attempt status.

`run_mock` treats a synthetic success as `submitted`. The Playwright path treats the same kind of mock page as simulated and not submitted. Those are two result policies.

## 3. Reusable services

Keep and reuse:

- Phase 11 authorization, preflight, idempotency key, active-request partial unique index, and confirmed-job partial unique index.
- Phase 11 events, evidence, and intervention rows.
- Phase 12 lease columns from migration `0049`, `browser_workers`, Playwright contexts, and the loopback mock site.
- Fernet encryption already used by browser credentials. This phase does not put candidate passwords in the browser.
- Phase 8 tables and APIs, without pointing them at application submission.

## 4. Browser runtime integration

The orchestrator calls a destination adapter. The mock adapter returns a structured result and does not launch Chromium. The Playwright adapter launches a context, navigates only to `127.0.0.1` or `localhost`, and returns the same result shape. The adapter does not change request status. The orchestrator applies the transition.

`PLAYWRIGHT_RUNTIME_ENABLED` stays false by default. The candidate mock API uses the mock adapter unless that flag is on. The worker process still refuses to start when the flag is false.

## 5. Authorization boundaries

Candidate grant and revoke stay in the Phase 11 service. The worker cannot grant authorization. Before claim, before navigation, and before a simulated confirmation, the orchestrator rechecks ownership, version, resume, job, destination, cancellation, expiry, revocation, and an existing `submitted` row.

## 6. Idempotency boundaries

One boundary: `application_execution_requests.idempotency_key`, plus the partial unique indexes for one active request per preparation and one `submitted` row per candidate and job. Adapters do not create a second request.

## 7. Queue and lease ownership

The Phase 11 request is the only application task record. Claim is one conditional update from `queued` to `claimed` with `lease_owner` and `lease_expires_at`. Phase 8 `claim_next` is not used. A completion update requires the same lease owner and an unexpired lease.

## 8. Cancellation and revocation races

Cancellation of a queued row sets `cancelled`. Cancellation after claim sets `cancel_requested` and the orchestrator stops at the next checkpoint. If navigation already happened, the result stays uncertain instead of reporting a clean cancel. Revocation uses the Phase 11 authorization row and the same checkpoint.

## 9. Uncertain outcomes

A missing simulated marker, a lost lease after navigation, or an uncertain scenario sets `outcome_uncertain` and does not move the row to `submitted`. A later dispatch of that row raises `REVIEW_REQUIRED`.

## 10. Evidence storage

One `application_execution_evidence` row per result: kind, confirmation reference, runtime name, and browser version when a browser ran. No screenshot, no resume text, no storage path, no OTP.

## 11. Migration requirements

Alembic `0050` extends the request status check and rebuilds `uq_execution_active_preparation` so the new in-progress statuses remain covered by the one-active-request rule. Downgrade restores the `0049` constraint and index. No new table. Disposable PostgreSQL on port `5433` only.

## 12. Proposed unified architecture

Candidate authorization and `request_execution` stay as they are. `run_mock` and the Playwright worker both call one orchestrator. The orchestrator walks:

`queued → claimed → browser_starting → context_created → navigating → executing`

and then one of `human_intervention_required`, `submission_pending_confirmation` (simulated), `submission_failed`, `outcome_uncertain`, `cancelled`, or `blocked`.

`submitted` remains the employer-confirmation state. This phase does not set it. `resuming` is the transition after a resolved synthetic intervention, then `executing` again. `worker_lost` is the terminal status when an unnavigated lease expires past the attempt limit; otherwise the row returns to `queued`.

Phase 14 does not start.
