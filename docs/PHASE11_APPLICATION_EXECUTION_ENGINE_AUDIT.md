# Phase 11 — Application Execution Engine

**Status:** IMPLEMENTED AND VALIDATED
**Production readiness:** Not production-ready. Phase 12 has not been started.

This phase adds a controlled path from an approved preparation to a candidate-authorized mock execution. It does not submit an application to an employer, and it does not enable live browser workers or job discovery.

## 1. Implemented components

- Candidate submission authorization, separate from preparation approval, candidate consent, and Internal Agent approval.
- Preflight checks for account, ownership, job, both current approvals, preparation version, resume, required answers, destination policy, and an existing confirmed execution.
- Execution requests, attempts, append-only events, evidence references, and human-intervention records.
- Idempotency keys, a partial unique active-request index, and a partial unique confirmed-submission index.
- Mock execution adapter. It opens and closes the existing in-process isolation context and does not call the Phase 8 worker claim path.
- Destination capability registry. `mock.applyxai.test` is `authorized_browser` and mock-only. `linkedin.com` and `naukri.com` are `blocked`.
- Candidate, assigned Internal Agent, and Super Admin pages.
- Alembic `0048`.

## 2. Reused components

- `application_preparations`, preparation versions, and candidate/agent approval rows. A version change expires open authorizations.
- Global candidate identity, staff assignment checks, and institute boundaries already enforced by those services.
- `application_destinations` as the policy boundary for a destination URL. The host must match a registry row. URLs must be `https`, without userinfo, and without a numeric host. No DNS lookup is performed.
- `browser_isolation` for the mock session only. That dictionary is not production browser isolation and does not launch Playwright.
- Existing audit-style execution events on the new event table. The historical `applications` and `automation_jobs` tables are not written by this engine.

## 3. Database schema and migration

Revision `0048` follows `0047`. It creates:

- `application_destinations`
- `application_execution_authorizations`
- `application_execution_requests`
- `application_execution_attempts`
- `application_execution_events` (this is also the status history)
- `application_execution_evidence`
- `application_execution_interventions`

Partial unique indexes:

- `uq_execution_authorization_open` on `(preparation_id, version)` while status is awaiting or authorized.
- `uq_execution_active_preparation` on `preparation_id` while the request is active.
- `uq_execution_confirmed_job` on `(candidate_user_id, job_id)` where status is `submitted`.

`browser_execution_id` is a nullable foreign key. Mock runs leave it null.

Development SQLite `storage/applyxai.db` was upgraded in place to `0048` and was not downgraded. The three seed destinations are present.

Disposable PostgreSQL 18.6 on `127.0.0.1:5433`, database `applyxai_phase103`, role `applyxai_test`, was upgraded `0047` → `0048`. Downgrade `0048` → `0047` dropped only the execution tables. Counts stayed at 9 jobs, 1 application, and 9 preparations. The catalogue title `Keep me` remained. Upgrade returned the database to `0048`. The cluster was stopped afterward. Its password is not recorded. The PostgreSQL service on port `5432` was not modified.

Historical SQLite revision `0040` still cannot alter constraints. It was not edited. The `0048` SQLite test stamps an empty file at `0047` and then upgrades and downgrades `0048`; it does not replay `0001`–`0046`.

## 4. State machine

Authorization statuses, granted and revoked only by the candidate:

`awaiting_candidate_authorization` → `authorized` → `consumed`, `revoked`, or `expired`

A changed preparation version expires an open authorization. A consumed, revoked, or expired authorization cannot start another execution.

Execution request statuses and permitted transitions:

| From | To |
| --- | --- |
| `queued` | `claimed`, `cancelled`, `expired` |
| `claimed` | `preflight`, `cancelled` |
| `preflight` | `running`, `blocked`, `cancelled` |
| `running` | `human_intervention_required`, `submission_pending_confirmation`, `submission_failed`, `cancelled` |
| `human_intervention_required` | `running`, `cancelled`, `blocked` |
| `submission_pending_confirmation` | `submitted`, `submission_failed` |
| `submitted`, `submission_failed`, `cancelled`, `expired`, `blocked` | none |

Invalid transitions are rejected. Each transition records previous status, new status, actor, reason, attempt when one exists, and a correlation id.

`submitted` is set only after the server creates a confirmation reference. A missing confirmation stays `submission_pending_confirmation` with `outcome_uncertain`, and a later run raises `REVIEW_REQUIRED`. That `submitted` value is an execution-request status. It does not change `applications.status`, and the preparation monitor continues to report submitted as 0.

The request is created as `queued` only after preflight. Draft and awaiting-authorization live on the authorization record, not on the request.

## 5. Authorization model

The candidate must confirm this statement:

`I authorize submission of this application for this job only. I can revoke it before it is consumed.`

The confirmation screen shows employer, job title, location, destination URL, resume name, answered questions, shared information, mock mode, expiry, and that the authorization is for this application only.

There is no agent endpoint that grants candidate authorization. General consent, resume upload, candidate approval, and agent approval do not authorize execution.

## 6. API list

Candidate, under `/api/application-executions`:

- `GET /`
- `POST /authorizations`
- `GET /authorizations/{id}`
- `POST /authorizations/{id}/grant`
- `POST /authorizations/{id}/revoke`
- `POST /requests`
- `GET /{id}`
- `POST /{id}/cancel`
- `POST /{id}/mock-run`
- `POST /{id}/interventions/resolve`

Internal Agent, under `/api/staff/application-executions`, platform host and staff membership required:

- `GET /`
- `GET /{id}`
- `POST /{id}/interventions`

The list includes a request only when `assert_candidate_assignment` succeeds. Answers are omitted.

Super Admin, under `/api/admin/application-executions`:

- `GET /monitoring`
- `GET /destinations`
- `POST /destinations`

Saving a destination cannot unblock LinkedIn or Naukri. Monitoring returns counts and average duration only.

## 7. Frontend pages

Existing navigation was extended:

- Candidate `/app/executions` — Submission authorization
- Internal Agent `/internal/executions` — Execution queue
- Super Admin `/admin/executions` — Execution monitor

`npx tsc --noEmit` and `npm run build` exited 0. The production bundle is `dist/assets/index-DcFE7f7T.js`. The existing large-chunk warning remains.

## 8. Security controls

- Server-side preflight ignores client status, candidate ids, and authorization flags.
- Another candidate's preparation is not found. An unassigned agent is omitted from the queue and denied on direct read.
- Resume must belong to the candidate and match the preparation's customized resume id.
- Destination policy rejects blocked and unknown hosts.
- OTP values are not stored. Intervention detail records `stores_otp: false`. Resolution must be `human_confirmed`.
- Public execution payloads do not include storage paths, passwords, or access tokens.
- Mock mode refuses a destination that is not mock-only.

## 9. PostgreSQL and concurrency evidence

Two independent sessions requested the same authorized preparation with different idempotency keys:

- 1 committed
- 1 rejected with `DUPLICATE_EXECUTION`
- 1 request row, status `queued`

A second race claimed and cancelled the same queued request:

- claim committed and cancel committed
- final status `claimed`
- `cancel_requested` true
- status was not `submitted`

The cancel that loses the queued update records cancellation on the claimed row instead of writing a second status. The mock runner checks that flag before it can record a confirmation.

SQLite file concurrency in `test_concurrent_claim_has_one_winner` also produced one committed mock confirmation and one rejected claim.

## 10. Browser walkthrough

Synthetic accounts already in the development database were used. The local test password was used and is not recorded here. No employer site was opened.

The Phase 11 catalogue job `Phase103 Platform Engineer` had an empty URL. That local row was set to `https://mock.applyxai.test/jobs/phase103`. LinkedIn and Naukri catalogue rows were not changed.

Candidate `phase103.candidate@example.com` opened `/app/executions`. The screen showed Phase103 Labs, Phase103 Platform Engineer, Bengaluru, the mock URL, resume name `Customized for Phase103 Platform Engineer`, the three required answers, mock mode, expiry, and the authorization statement. Authorize-and-run produced:

`Phase103 Platform Engineer · submitted · submitted: yes · confirmation mock-7bfe32c3a4f3`

The preparation line on the same page stayed `not submitted`.

Database check after that run:

- execution status `submitted`, mode `mock`, confirmation `mock-7bfe32c3a4f3`, `browser_execution_id` null
- no `applications` row for that candidate and job
- `browser_executions` count 0

Internal Agent `phase103.agent@example.com` saw `Phase103 Labs · Phase103 Platform Engineer · version 3 · submitted` and no answers or credentials.

Super Admin `phase103.admin@example.com`:

- Execution monitor: Total 1, Confirmed 1, Queued 0, Running 0
- Destinations: `linkedin.com` blocked, `naukri.com` blocked, `mock.applyxai.test` authorized_browser, all mock-only
- Preparation monitor: Total 2, Submitted 0, `agent_approved` 2

## 11. Automated tests

`backend/tests/test_application_execution.py` and `backend/tests/test_application_preparation.py`: 18 passed.

`test_browser_executions.py`, `test_discovery_hardening.py`, `test_tenant_enforcement.py`, `test_hostname_resolver.py`, `test_auth_api.py`, `test_resumes_api.py`, and `test_models.py`: 102 passed.

Execution coverage includes separate candidate authorization, agent inability to grant it, revoked and expired authorization, version invalidation, blocked LinkedIn host, duplicate request, uncertain outcome with no retry, intervention without storing an OTP, cancellation, one concurrent winner, and the `0048` upgrade/downgrade on SQLite from a `0047` stamp.

## 12. Feature flags

| Flag | State |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |

The application `DATABASE_URL` scheme remains `sqlite`.

## 13. Known limitations and production blockers

- Mock confirmation is not an employer submission. No live destination was contacted.
- Browser workers stay disabled. The mock path does not claim a worker. In-process isolation is not a production browser boundary. Playwright is not installed or launched.
- LinkedIn and Naukri have no authorized integration and stay blocked.
- Uncertain destination outcomes require review. There is no blind retry.
- Tenant enforcement remains off. Assignment checks still apply to staff execution reads.
- SQLite cannot replay historical revision `0040`. PostgreSQL can.
- Monitoring counts are operational totals. They do not include resume text, answers, or credentials.
- This is not a production deployment. Production infrastructure, production credentials, and the port `5432` cluster were not changed.

Phase 12 was not started.
