# Phase 10 — Candidate Application Preparation and Approval

**Status:** IMPLEMENTED AND TESTED
**Production readiness:** Not production-ready. Validation is local SQLite. PostgreSQL was not run. No application is submitted to an employer.

## Scope

Phase 10 adds a candidate-specific preparation workflow on the existing job catalogue. The existing `applications` table remains the desktop-automation record and was not given preparation statuses.

The workflow ends at an Internal Agent review of a prepared package. There is no `submitted` status and no employer-site submission.

`TENANT_ENFORCEMENT`, `JOB_DISCOVERY_ENABLED`, and `BROWSER_WORKERS_ENABLED` were not changed.

## What was reused

- `jobs` catalogue. A preparation references one job. Duplicate catalogue rows and jobs marked `needs_review` are not selectable.
- Candidate `users`, `user_profiles`, and `resumes`. The original resume row and file are not modified.
- `ai_service.complete` and `AiTask.RESUME_TAILOR`. No second AI gateway was added. Preparation falls back to a manual package when the gateway is unavailable or the generated text is not grounded.
- `staff_candidate_assignments` and `assert_candidate_assignment`.
- `notification_service.notify` with in-app links only.
- Existing candidate, Internal Agent, and Super Admin shells and navigation.

## New components

New tables were required because the automation `applications` record cannot represent this lifecycle.

| Table | Purpose |
| --- | --- |
| `application_preparations` | One candidate, one job, status, version, institute, assigned agent, assessment, package, answers, customized resume text |
| `application_preparation_events` | Authorized transition and review audit, including internal notes |
| `application_preparation_versions` | Package and resume text for a version |
| `application_preparation_approvals` | Version-bound candidate and agent approvals |

Active duplicate prevention is the partial unique index `uq_application_preparations_active_job` on `(user_id, job_id)` where status is not `cancelled` or `rejected`.

## State machine

Allowed transitions:

- `draft` → `job_selected`, `cancelled`
- `job_selected` → `eligibility_check`, `cancelled`
- `eligibility_check` → `preparation_in_progress`, `validation_required`, `cancelled`
- `preparation_in_progress` → `prepared`, `validation_required`, `cancelled`
- `prepared` → `validation_required`, `ready_for_candidate_review`, `cancelled`
- `validation_required` → `preparation_in_progress`, `ready_for_candidate_review`, `cancelled`
- `ready_for_candidate_review` → `candidate_changes_requested`, `candidate_approved`, `cancelled`
- `candidate_changes_requested` → `preparation_in_progress`, `cancelled`
- `candidate_approved` → `agent_review_pending`, `ready_for_candidate_review`, `cancelled`
- `agent_review_pending` → `agent_changes_requested`, `agent_approved`, `on_hold`, `rejected`
- `agent_changes_requested` → `preparation_in_progress`, `cancelled`
- `agent_approved` → `on_hold`, `candidate_changes_requested`
- `on_hold` → `agent_review_pending`, `cancelled`
- `rejected` and `cancelled` have no outgoing transition

Creating a draft records `draft` and then moves to `job_selected`. Invalid transitions return 409. A later edit after approval bumps the version, marks the approval invalidated, and requires review again. Approval rows are not rewritten except for `withdrawn_at`.

Candidate consent is exactly: “I approve this application package for this job only. This does not authorize submission.”

## APIs

Candidate, under `/api/application-preparations`:

- `POST /` create or return the active preparation. Body: `job_id`, `idempotency_key`.
- `GET /` list the signed-in candidate’s preparations.
- `GET /{id}`
- `POST /{id}/assess`
- `POST /{id}/prepare`
- `POST /{id}/answers`
- `POST /{id}/changes`
- `POST /{id}/approve`
- `POST /{id}/withdraw`
- `POST /{id}/agent-review` sends the current approved version to the assigned Internal Agent.
- `POST /{id}/cancel`
- `GET /{id}/events` excludes internal notes.

Internal Agent, platform host, under `/api/staff/application-preparations`:

- `GET /`
- `GET /{id}`
- `POST /{id}/decision` with `approve`, `changes`, `hold`, or `reject`.

Super Admin, platform host, under `/api/admin/application-preparations`:

- `GET /` returns status counts, total, `submitted: 0`, and a live-AI count. It does not return answers or notes.

Institute member, under `/api/institute/application-preparations`:

- `POST /` for an actively assigned student of the server-selected institute.
- `GET /` for that institute only.

The client does not choose the candidate, institute, agent, or status. Ownership and assignment are resolved on the server.

## Eligibility and preparation

Each assessment item records the requirement, the candidate information used, a result (`meets_requirement`, `partial_match`, `does_not_meet`, `unknown`, `not_applicable`), missing information, an explanation, and whether manual verification is required. Missing optional profile data stays `unknown`. It does not by itself reject the candidate. The assessment is labeled decision support.

The package is built from the stored profile and resume. Required answers for notice period, work authorization, and availability stay empty until the candidate submits them. Skills that are not on the profile are removed. If AI is unavailable, or its text is not grounded in the profile, the result is `provider: manual` and `ai_live: false`.

Customized resume text is stored on the preparation version. The response does not include a storage path.

## Frontend

- Candidate: `/app/preparations` — list, eligibility, resume text, answers, approval, withdrawal, and send to the assigned agent.
- Internal Agent: `/internal/preparations` — assigned packages with approve, change request, hold, and reject. The note is internal.
- Super Admin: `/admin/preparations` — counts only.

The existing Applications navigation remains the automation list.

## Security controls

- Another candidate receives 404 for a preparation they do not own.
- An institute list returns only rows for that institute. Creating a preparation for a student without an active assignment returns 404.
- An Internal Agent without an active assignment receives 403. After a package is sent, a different agent receives 404.
- Candidate event lists omit internal notes.
- Approval requires the exact consent string and the current version. Withdrawal is a separate event.
- Document responses do not expose resume storage paths.
- Admin monitoring does not include answers or internal notes.

## Files

Created:

- `backend/app/models/application_preparation.py`
- `backend/app/services/application_preparation_service.py`
- `backend/app/api/application_preparations.py`
- `backend/alembic/versions/20261202_0046_application_preparations.py`
- `backend/tests/test_application_preparation.py`
- `frontend/src/pages/app/Preparations.tsx`

Modified:

- `backend/app/models/__init__.py`
- `backend/app/main.py`
- `backend/app/api/institute.py`
- `frontend/src/App.tsx`
- `frontend/src/layouts/AppShell.tsx`
- `frontend/src/pages/internal/Pages.tsx`
- `frontend/src/services/endpoints.ts`

## Migration

Revision `0046`, down revision `0045`. Upgrade creates the four tables, foreign keys, lookup indexes, and the partial active-job index. Downgrade drops only those preparation tables.

Disposable SQLite test: stamp `0045`, upgrade `0046`, downgrade `0045`. The pre-existing job row remained. This is included in `test_revision_0046_drops_only_preparation_tables`.

The local development SQLite database used by the running API is at Alembic `0046 (head)`. That upgrade is additive. It was not downgraded.

PostgreSQL: `TEST_POSTGRES_URL` is unset. PostgreSQL migration was not run.

## Tests

```
.\venv\Scripts\python.exe -m pytest backend/tests/test_application_preparation.py backend/tests/test_models.py -q --tb=line
```

Result: 18 passed, exit code 0. Five of those are Phase 10 tests and 13 are the existing model regression.

Covered: creation, idempotency, duplicate active job, missing-information eligibility, manual preparation when AI is unavailable, unsupported skill removal, original resume preservation, answer validation, exact consent, approval and withdrawal, version invalidation after a later answer, agent assignment, internal-note hiding, invalid cancel transition, institute isolation, HTTP ownership 404, and migration upgrade/downgrade.

The AI test forces `ai_available` to false. It verifies the manual path. It does not call a live provider.

Frontend typecheck:

```
npx tsc --noEmit --pretty false
```

Result: exit code 0, from `frontend`.

Browser: the signed-in Super Admin session opened `/admin/preparations`. The page showed “Preparation monitoring”, Total 0, Submitted 0, Live AI results 0. Candidate and Internal Agent screens were not clicked in that session because the signed-in account is an administrator.

## AI provider status

The existing gateway is used only when `ai_available(feature="applications")` is true. This environment was not used for a live generation. Unavailable or ungrounded output is stored as manual and is not presented as a live AI result. AI does not approve a package and does not make a hiring decision.

## Known limitations

- Job selection is an API operation. The candidate screen reviews an existing preparation; it does not yet contain a catalogue picker.
- The candidate screen does not yet render a separate change-request or event-history panel. Those actions exist on the API.
- The agent screen reviews status and records a decision. It does not yet render the full eligibility breakdown or a side-by-side file comparison. Comparison text is stored with the customized resume.
- There is no separate failure-operations screen beyond the status counts.
- Grounding is profile-token and skill-list filtering, not a document-understanding model.
- Notifications are in-app records. No external message was sent.
- PostgreSQL for revision 0046 was not executed.

## Not implemented, by design

Automatic employer submission, LinkedIn or Naukri automation, CAPTCHA or MFA bypass, browser-worker activation, live job collection, new job sources, an employer portal, a new identity system, production deployment, and Phase 11.

## Completion

**IMPLEMENTED AND TESTED**

Not production-ready. Stop here for review. Do not start Phase 11.
