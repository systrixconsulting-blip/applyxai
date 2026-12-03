# Phase 10.1 — Candidate and Internal Agent Workflow Completion

**Status:** IMPLEMENTED AND TESTED
**Production readiness:** Not production-ready. PostgreSQL was not run. No application was submitted.

Phase 10.1 completes the candidate, Internal Agent, and Super Admin screens on the Phase 10 preparation workflow. Migration `0046` and the preparation tables were reused. The automation `applications` table was not changed. `JOB_DISCOVERY_ENABLED` and `BROWSER_WORKERS_ENABLED` were not enabled.

## Candidate screen

`/app/preparations` now:

- Searches the existing catalogue (`GET /api/jobs/catalogue`) by text, city, and skill.
- Shows job details from `GET /api/jobs/catalogue/{id}`.
- Creates one preparation for the selected job, or opens the active preparation when that job already has one.
- Shows status, version, the full eligibility assessment, missing information, and manual-verification flags.
- Shows the original resume name, filename, and stored text preview beside the customized text. The storage path is not returned.
- Saves answers, requests changes, approves the current version, withdraws approval, and sends the package to the assigned agent.
- Shows approval history, including a later invalidation, and the candidate-visible event history.
- States that approval does not authorize employer submission. `submitted` stays false.

Jobs marked `needs_review` are rejected by the existing create rule and are excluded from the catalogue query.

## Internal Agent screen

`/internal/preparations` lists preparations for candidates with an active `staff_candidate_assignments` row. Opening one shows the candidate email, job, eligibility breakdown, missing information, unconfirmed answers, original and customized resume text, answer review, version history, and approval history. An approval from an older version returns 409.

A correction is visible to the candidate. An internal note is stored on an internal event and is omitted from the candidate event list and from Super Admin monitoring.

Approve, request corrections, hold, and reject send `expected_version`. None of these actions submits the application.

## Super Admin monitoring

`GET /api/admin/application-preparations` now returns status counts plus:

- failures (packages that stored an error; the workflow records a manual fallback rather than a failed status)
- validation required
- candidate review pending
- agent review pending
- manual or AI-unavailable preparations
- invalidated approvals
- live AI results
- submitted, which remains 0
- the latest non-internal audit events, limited to action and status fields

The response does not include answers, resume text, or internal notes. `/admin/preparations` renders these counts.

## Security checks

- Another candidate receives 404 for a preparation they do not own.
- A `needs_review` job returns 404 on create.
- An agent without an assignment receives 403. A different agent receives 404 after the package is assigned.
- Candidate and agent approval both reject an `expected_version` that is not the current version.
- Candidate events include a correction and exclude the internal note. Admin events also exclude note text.
- Resume responses contain the filename and preview, not `storage_path`.
- An institute list still returns only that institute’s rows.

Answer saves copy the JSON before writing it. A previous in-place edit could mark the preparation ready and then reload with empty answers. The saved answers now survive commit and refresh.

Ungrounded AI text is stored as `provider: manual` and `ai_live: false`. AI still cannot approve a package.

## Files

Modified:

- `backend/app/services/application_preparation_service.py`
- `backend/app/api/application_preparations.py`
- `backend/tests/test_application_preparation.py`
- `frontend/src/services/endpoints.ts`
- `frontend/src/pages/app/Preparations.tsx`
- `frontend/src/pages/internal/Pages.tsx`

No new table or migration.

## Tests

```
.\venv\Scripts\python.exe -m pytest backend/tests/test_application_preparation.py backend/tests/test_models.py -q --tb=line
```

19 passed, exit code 0. Six are preparation tests and 13 are the existing model regression.

```
npx tsc --noEmit --pretty false
npm run build
```

Both exited 0 from `frontend`. The production build completed with the existing large-chunk warning.

## Browser evidence

The IDE browser, signed in as Super Admin, opened `/admin/preparations` and showed Total 0, Submitted 0, Failures 0, Validation required 0, Candidate review pending 0, Agent review pending 0, Manual or AI unavailable 0, Invalidated approvals 0, and Live AI results 0. The page states that answers, documents, and internal notes are not included.

A local candidate account then searched the catalogue, selected **Phase101 Backend Engineer** at Phase101 Acme, and opened a version 1 preparation in `job selected`. Preparation showed the Python requirement as `meets_requirement`, the original file `phase101-original.pdf` with its stored text, and a customized text block that says the original file is preserved. The page stated submission was not authorized. After the required answers were saved, the candidate approved version 1 and sent it to the assigned agent. The list showed `agent review pending`, candidate `approved`, and `not submitted`.

The assigned agent opened `/internal/preparations`, saw the same job, the original and customized text, and the confirmed answers. Approval of version 1 ended at agent `approved` with **Submitted: no**.

The IDE browser was left signed in as `phase101.agent@example.com`. Sign in again to return to the Super Admin session.

## Known limitations

- PostgreSQL revision `0046` was not executed. `TEST_POSTGRES_URL` is unset.
- The original resume preview uses stored structured text. It does not render the PDF, and it does not reveal the file path.
- The live AI call in this environment did not produce grounded text. The package prepared before the fallback correction still shows `existing_gateway` with live AI set to no. Later ungrounded results are marked manual.
- Super Admin counts were viewed before this walkthrough created a preparation. They were not opened again after the agent session replaced the admin session.
- This is not production-ready and does not submit an application.

## Completion

**IMPLEMENTED AND TESTED**

Stop here for review. Do not start Phase 11.
