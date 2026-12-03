# Phase 10.2 — Enterprise Integration Validation

**Status:** PARTIALLY VALIDATED
**PostgreSQL:** BLOCKED
**Production readiness:** Not production-ready. Do not start Phase 11.

## 1. Repository inspection

ApplyX AI remains a separate FastAPI, SQLite-by-default application. The running configuration uses SQLite. `JOB_DISCOVERY_ENABLED` is false, `BROWSER_WORKERS_ENABLED` is false, and `TENANT_ENFORCEMENT` is false. Those flags were not changed.

The preparation workflow still uses `application_preparations` and does not write the automation `applications` status. There is no employer submission state.

Migrations on disk run from `0001` through `0046`, plus the new additive revision `0047`. Historical revision `0040` is unchanged.

## 2. Database and migration validation

Revision `0047` adds one partial unique index, `uq_preparation_approval_current`, on `(preparation_id, version, role)` where `withdrawn_at` is null. It does not change jobs, resumes, or automation applications.

Disposable SQLite test `test_revision_0047_adds_only_the_approval_index`: stamp `0045`, upgrade to `0047`, downgrade to `0046`. The pre-seeded job title and automation application row remained. Upgrade back to `0047` succeeded.

The local development SQLite database is at Alembic `0047 (head)`. That upgrade only added the index. It was not downgraded.

## 3. PostgreSQL

PostgreSQL validation is **BLOCKED**.

- `TEST_POSTGRES_URL` is unset.
- Port `127.0.0.1:5432` accepts TCP connections.
- The Docker daemon is not running, so a disposable container was not started.
- One connection with the user named in `docker-compose.yml` failed: `password authentication failed for user "applyxai"`.
- No other passwords were tried. The migration chain was not executed on PostgreSQL. SQLite is not a substitute for that result.

## 4. Resume documents

Preparation now writes a separate one-page PDF through the existing private resume storage layout, `resumes/<user id>/<generated name>.pdf`. The original file bytes are not rewritten. The generated resume is a different row, is not the default, and is marked `generated_by: preparation` so it does not consume a library slot.

The PDF text is the customized text already limited to stored profile facts. `pypdf` extracted `Python` from a generated file whose profile did not contain `Kubernetes`, and `Kubernetes` was absent.

API responses still omit `storage_path`. Candidate download uses the existing owner-only `GET /api/resumes/{id}/download`. An assigned agent downloads through `GET /api/staff/application-preparations/{id}/documents/{resume_id}` after assignment and after the file is checked to be the source or customized resume for that preparation. Another candidate cannot load the generated resume row.

The candidate and agent screens show the text extracted from the PDF and a download link. This is the generated file, not only the earlier placeholder sentence.

## 5. AI provider

The existing gateway is configured in the local database: enabled, provider `openai`, applications feature on. The key was not printed.

One live call used synthetic text only: skill Python, with an instruction not to add employers or education. The provider returned a 14-character completion. No usage or cost record exists in the gateway; the response usage block is discarded. The client timeout is 90 seconds. There is no retry loop. Timeout and live-provider outage were not fault-injected.

A separate allowlist check on that short completion found 2 tokens outside the probe's tiny word list, so that sentence is not treated as fully grounded. The preparation service still stores ungrounded provider text as `provider: manual` and `ai_live: false`. Forcing the provider off is covered by the preparation tests. AI cannot approve or submit an application; those actions remain human endpoints.

## 6. Monitoring and workflow

`test_monitoring_counts_follow_the_versioned_workflow` created a synthetic preparation and checked the database counts:

- validation required after preparation with unanswered required questions
- agent review pending after candidate approval and send
- invalidated approvals equal to 1 after a correction created version 2
- invalidated approvals return to 0 after the new candidate and agent approvals, while the version 1 candidate approval stays marked invalidated
- manual preparations at least 1
- live AI results 0
- total 1
- submitted 0

The overview text did not contain the internal note, the candidate answer, or a storage path.

A correction from `agent_changes_requested` can now start a new preparation version. A later edit after approval marks the candidate approval invalidated instead of silently keeping it.

Concurrent candidate approvals were run on a file-backed SQLite database with two connections, three times. Exactly one attempt committed, and exactly one current candidate approval remained. The in-memory test pool was not used for that test because it shares one connection.

## 7. Browser

This phase did not repeat the three-role browser walk. The IDE browser was left signed in as the Phase 10.1 agent, and the Super Admin password was not available to sign in again. The new PDF link and the full monitoring counts were verified through the service tests and `pypdf`, not by a new click-through. The earlier browser walk in `docs/PHASE10_1_CANDIDATE_AGENT_UI_COMPLETION_AUDIT.md` still shows a package ending at agent approved with submitted equal to no.

## 8. Regression

```
.\venv\Scripts\python.exe -m pytest backend/tests/test_application_preparation.py backend/tests/test_auth_api.py backend/tests/test_tenant_enforcement.py backend/tests/test_browser_executions.py backend/tests/test_discovery_hardening.py backend/tests/test_resumes_api.py backend/tests/test_models.py -q --tb=line
```

97 passed, exit code 0.

An earlier combined run also included `test_admin_domains.py` and `test_hostname_resolver.py`. Those failed before any preparation assertion with `SUFFIX_LIST_UNAVAILABLE` / `Domain classification is unavailable`. That is an environment failure of the public-suffix list, not a preparation change. They were not re-run after the suffix data was repaired, because it was not repaired in this phase.

Frontend:

```
npx tsc --noEmit --pretty false
npm run build
```

Both exited 0. The production build completed with the existing large-chunk warning.

## 9. Files

Modified:

- `backend/app/models/application_preparation.py`
- `backend/app/services/application_preparation_service.py`
- `backend/app/services/resume_service.py`
- `backend/app/api/application_preparations.py`
- `backend/tests/test_application_preparation.py`
- `frontend/src/pages/app/Preparations.tsx`
- `frontend/src/pages/internal/Pages.tsx`
- `frontend/src/services/endpoints.ts`

Created:

- `backend/alembic/versions/20261202_0047_preparation_approval_uniqueness.py`

## 10. Limitations

- PostgreSQL through `0047` was not run.
- AI timeout, retry, and live failure were not injected. Cost is not recorded.
- The live completion was a 14-character synthetic probe, not a full resume generation.
- The new PDF download was not clicked in the browser.
- Institute domain tests that need the suffix list did not pass in this environment.
- No employer site was contacted. Discovery and browser workers stay off.

## 11. Phase 11 recommendation

Do not start Phase 11. Provide a disposable `TEST_POSTGRES_URL` and run the migration chain through `0047` before treating the database layer as validated. Application execution, browser workers, and job discovery should stay disabled until that PostgreSQL run and an explicit acceptance of Phase 10.2.

## Completion

**PARTIALLY VALIDATED**
