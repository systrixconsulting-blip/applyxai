# Phase 12 — Browser infrastructure

**Status:** IMPLEMENTED AND VALIDATED
**Production readiness:** Not production-ready. Phase 13 has not been started.

The Playwright runtime launches a real Chromium context for synthetic, loopback pages. It does not submit applications, and it does not turn on browser workers or job discovery.

## 1. Existing architecture

Phase 8 `claim_next` and the Celery recovery task return immediately while `BROWSER_WORKERS_ENABLED` is false. That path also depends on browser consent, which is not Phase 11 submission authorization. Phase 11 `run_mock` still uses the in-process isolation dictionary and does not launch a browser.

The new runtime does not call `claim_next` and does not add a second queue table. It claims Phase 11 `application_execution_requests` with a database lease and registers the OS process on the existing `browser_workers` table. The architecture notes are in `docs/PHASE12_BROWSER_INFRASTRUCTURE_ARCHITECTURE_AUDIT.md`.

## 2. Implemented components

- `playwright_runtime.py`: Chromium launch, one context per execution, loopback allow-list, download directory cleanup, screenshots off.
- `playwright_worker_service.py`: registration, heartbeat, atomic claim, authorization recheck, simulated confirmation, intervention pause and resume, lease recovery.
- `playwright_worker.py`: a separate process. It exits immediately when the runtime flag is false.
- `mock_destination.py`: pages on `127.0.0.1` only (landing, login, form, upload, questions, review, simulated confirmation, synthetic challenge, failure, slow, unexpected).
- Alembic `0049` lease and worker-runtime columns.
- Super Admin execution monitor shows runtime state, worker health, and context count.

Phase 11 remains the authority for authorization and for the `submitted` status. A mock confirmation page sets `simulated_confirmation` and `submission_pending_confirmation`. It does not set `submitted` and does not write `applications`.

## 3. Playwright and browser versions

| Item | Value |
| --- | --- |
| Playwright package | 1.65.3 |
| Engine | Chromium |
| Browser | Chrome for Testing 159.0.8154.6 (Playwright build 1255) |
| Operating system | Windows 10 |
| Launch | headless |
| Screenshots and traces | off |

A browser process launched and opened the local mock page. Package installation alone is not the evidence used here.

Measured on this machine, one headless browser:

- Launch: 587 ms
- Context creation and marker write: 126 ms
- Playwright Chromium working set: about 162 MB
- Stable local concurrency exercised: 2 contexts in one browser, and 2 competing claimers

That is not a capacity claim for hundreds of sessions.

## 4. Worker architecture

`python -m backend.app.playwright_worker` is a different process from Uvicorn. With the runtime flag set only in that process, it registered worker `pw-process`, stored its process id and browser version, claimed one queued request, and recorded a simulated confirmation.

Celery `applyxai.recover_browser_executions` is unchanged and still returns immediately while `BROWSER_WORKERS_ENABLED` is false. Durable ownership is the database lease, not Redis.

## 5. Isolation evidence

Two contexts were open at the same time against `http://127.0.0.1`. Each page kept its own cookie, local storage, and session storage (`candidate-a` and `candidate-b`). Session storage was read on the same page that wrote it, because a browser does not copy session storage into a new page. A download of the synthetic file stayed in that context's temporary directory and the directory was removed when the context closed.

`https://www.linkedin.com` and `https://www.naukri.com` are rejected before navigation. The worker navigates only to the loopback base, and only when the destination row is `mock.applyxai.test`, `authorized_browser`, and mock-only.

## 6. Queue and lease

Claim is one conditional update from `queued` to `claimed` with an empty `lease_owner`. PostgreSQL, two independent sessions: 1 claimed, 1 empty. Final status `claimed`, not `submitted`.

An expired lease raises `LEASE_LOST` before navigation and does not set a simulated confirmation. Recovery returns that unnavigated request to `queued` and clears the owner. A request that has already navigated, or that is paused for a person, is marked uncertain and is not retried into `submitted`.

## 7. Authorization, cancellation, and intervention

The worker does not grant authorization. Before claim and before the simulated confirmation it checks revocation, expiry, preparation version, resume, job, destination, and an existing `submitted` row.

A synthetic challenge pauses at `human_intervention_required` with `stores_otp: false`. Resume is rejected until the candidate or assigned agent resolves it. After resolution, the mock confirmation is simulated and the request is still not `submitted`.

## 8. Tests

`backend/tests/test_playwright_runtime.py`: 9 passed.

Covered: runtime default off, LinkedIn and Naukri URLs blocked, disabled runtime does not claim, real browser launch, context isolation, download cleanup, simulated confirmation, intervention pause and resume, expired lease, one winner of two claims, a separate worker process, and development SQLite upgrade to `0049`.

Frontend `tsc --noEmit` exited 0.

## 9. PostgreSQL

Disposable PostgreSQL 18.6 on `127.0.0.1:5433`, database `applyxai_phase103`, role `applyxai_test`.

- Upgrade `0048` → `0049`
- Downgrade `0049` → `0048` left Alembic at `0048`, 10 jobs, title `Keep me`, and removed `lease_owner`
- Upgrade back to `0049`
- Concurrent claims: 1 claimed, 1 empty

The cluster was stopped. Its password is not recorded. The PostgreSQL service on port `5432` was not modified. Development SQLite was upgraded to `0049` and was not downgraded.

## 10. Feature flags

| Flag | State |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |
| `PLAYWRIGHT_RUNTIME_ENABLED` | false |
| `PLAYWRIGHT_SCREENSHOTS_ENABLED` | false |

The worker process and the tests turn the Playwright flag on only inside that process. The application default remains false.

## 11. Limitations and production blockers

- Phase 11 `run_mock` is still the in-process dictionary path. The Playwright path is a separate, default-off runtime.
- Phase 8 `claim_next` stays disabled with `BROWSER_WORKERS_ENABLED`.
- No employer site, LinkedIn, or Naukri page was opened. No real application was submitted.
- Credential storage remains the existing Fernet helper derived from the application secret. This phase did not put a candidate password in the browser.
- Screenshots and traces are off. Evidence is a simulated confirmation reference, not a browser trace.
- Lease recovery for a crash after navigation keeps the outcome uncertain instead of retrying.
- One local workstation, one browser, and about 162 MB of Playwright process memory is the measured footprint. Worker CPU and memory limits are configuration values, not cgroup enforcement on this Windows host.
- This is not a production deployment.

Phase 13 was not started.
