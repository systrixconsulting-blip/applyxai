# Phase 11 — Existing execution architecture

**Status:** Inspection complete. Implementation and validation are recorded in `PHASE11_APPLICATION_EXECUTION_ENGINE_AUDIT.md`.
**Production readiness:** Not assumed.

## 1. What already exists

### Preparation, not submission

`application_preparations`, `application_preparation_versions`, `application_preparation_events`, and `application_preparation_approvals` (Alembic `0046` and partial unique index `0047`) hold the package, the version, and the candidate and Internal Agent approvals.

Candidate approval consent is exactly: "I approve this application package for this job only. This does not authorize submission." Agent approval is a separate row. Neither status is `submitted`. `admin_overview` reports submitted as 0.

A new preparation version invalidates the prior candidate approval inside the preparation service. That invalidation is not a submission authorization.

### Automation applications

`applications` is the desktop automation catalogue. Status values are discovered, queued, running, applied, failed, skipped, external, and cancelled. `user_id` plus `job_id` is unique. `automation_jobs` is the candidate desktop agent queue, including LinkedIn as a default source. Those rows are historical and must not be overwritten or used as the execution state machine.

### Browser workers

Phase 8 tables are `browser_executions`, `browser_workers`, `browser_execution_events`, `browser_credentials`, `browser_consents`, and `browser_interventions` (Alembic `0043`).

`claim_next` returns nothing while `BROWSER_WORKERS_ENABLED` is false. `run_claimed` opens `browser_isolation`, which is an in-process dictionary per execution id. It does not launch Playwright and does not open a website. `browser_consents` is one general row per candidate. It is not job-specific and must not be treated as submission authorization. Credentials are Fernet ciphertext and are not selected into API responses.

### Other reused controls

- Staff access uses `assert_candidate_assignment`.
- Institute serving stays behind `TENANT_ENFORCEMENT`, which remains false.
- Resume downloads are owner-only, and agent document access requires the current assignment.
- The AI gateway cannot approve or submit.
- Job catalogue rows already carry `job_url`, company, title, and city.
- Audit events already exist as append-only preparation events and browser events.

## 2. Missing capabilities

- A candidate authorization bound to one candidate, job, preparation version, destination, resume, expiry, and revocation state.
- An execution request and attempt that can be queued, cancelled, paused, or left uncertain without writing `applications.status`.
- A destination capability registry that blocks LinkedIn and Naukri and allows only an approved path.
- Duplicate-execution constraints and a rule that an uncertain submission is not retried.
- Monitoring counts that exclude answers, resume text, and credentials.

## 3. Risks

- Reusing `applications.status = applied` would mark a preparation as submitted.
- Reusing `browser_consents` would treat a general browser opt-in as permission to apply.
- Calling `claim_next` would still no-op while the worker flag is false, and enabling that flag is prohibited.
- The in-process isolation dictionary is not production browser isolation.
- A timeout after a click, if retried blindly, can duplicate an employer application. This phase must not contact employers.

## 4. Implementation plan

Add Alembic `0048` after `0047` with:

- `application_destinations`
- `application_execution_authorizations`
- `application_execution_requests`
- `application_execution_attempts`
- `application_execution_events` (this is also the status history)
- `application_execution_evidence`
- `application_execution_interventions`

Do not add a second browser-worker queue. The mock adapter records an attempt, opens and closes one `browser_isolation` context, and does not call `claim_next`. A nullable `browser_execution_id` is reserved and stays null while workers are disabled.

Do not insert or update `applications` or `automation_jobs`.

Authorization states: `awaiting_candidate_authorization`, `authorized`, `revoked`, `expired`, `consumed`. Only the candidate grants or revokes. A preparation version change expires the authorization and cancels a not-yet-submitted request.

Execution states: `awaiting_authorization`, `authorized`, `queued`, `claimed`, `preflight`, `running`, `human_intervention_required`, `submission_pending_confirmation`, `submitted`, `submission_failed`, `cancelled`, `expired`, `blocked`. `submitted` requires a mock confirmation id. Missing confirmation stays `submission_pending_confirmation` and cannot be retried.

Seed `mock.applyxai.test` as `authorized_browser` and mock-only. Seed `linkedin.com` and `naukri.com` as `blocked`.

Flags stay false. No employer contact. No Phase 12.
