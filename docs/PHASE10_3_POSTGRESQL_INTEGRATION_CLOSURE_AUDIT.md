# Phase 10.3 — PostgreSQL and Integration Closure

**Status:** VALIDATED
**Production readiness:** Not production-ready. Phase 11 has not been started.

## 1. Environment

| Item | Value |
| --- | --- |
| Application database | SQLite, existing development file, Alembic `0047` |
| Disposable PostgreSQL | 18.6, `127.0.0.1:5433`, database `applyxai_phase103`, role `applyxai_test` |
| Authentication | `scram-sha-256` on the disposable cluster only |
| Existing cluster | PostgreSQL 18 service on port `5432` was not modified |
| Public suffix list | `publicsuffixlist==1.1.2.20261130` installed in the project virtualenv |

The disposable cluster was created with `initdb` in a temporary directory and stopped after the checks. Its password is not recorded. The development SQLite file was not reset, downgraded, or overwritten. Production credentials were not changed.

## 2. Migration chain

On the empty disposable database, Alembic upgraded from base through `0047` in order: `0001` … `0040` … `0047`. Historical revision `0040` was not edited. PostgreSQL completed `0040`; the SQLite limitation is separate below.

After upgrade:

- Alembic version: `0047`
- Partial unique index: `uq_preparation_approval_current` on `(preparation_id, version, role)` where `withdrawn_at IS NULL`
- Foreign keys on `application_preparation%` tables: 10

A catalogue job titled `Keep me` and an automation application in status `discovered` were inserted. Downgrade `0047` → `0046` removed only the approval index. The job title and application status remained. Upgrade back to `0047` left Alembic at `0047`.

### Historical SQLite revision 0040

A separate empty SQLite file was upgraded from base. It stopped at `0040` with:

`NotImplementedError: No support for ALTER of constraints in SQLite dialect.`

`0040` was not modified. The development database was not used for this probe.

## 3. PostgreSQL transactions

Separate sessions and independent transactions were used.

| Check | Result |
| --- | --- |
| Two simultaneous candidate approvals | 1 committed, 1 rejected (`OUTDATED_VERSION`) |
| Current candidate approvals after that race | 1 |
| Repeated approval of the same version | rejected (`OUTDATED_VERSION`), 0 additional commits |
| Correction versus approval, saved answers | 1 approval committed, 1 correction rejected |
| Four further correction-versus-approval races | 4 corrections committed, 4 approvals rejected |
| Inconsistent approval-plus-correction states | 0 |
| Forced rollback before commit | status unchanged, approval count unchanged |
| Duplicate preparation | second `create_draft` returned the same row; a second active insert was rejected; 1 active row remained |

PostgreSQL enforced the partial unique index. A correction could not leave an approved row without a current approval, and an approval could not leave a correction request with a current approval.

## 4. AI gateway

The existing gateway was exercised with synthetic facts and a local HTTP stand-in. No candidate personal information was sent to an external provider. No live provider call is claimed for this phase.

| Case | Evidence |
| --- | --- |
| Valid structured response | content `Python`; prompt tokens 4; completion tokens 1 |
| Invalid response schema | `AI_ERROR` after 1 attempt |
| Unsupported facts | generated text containing an invented employer was discarded; provider `manual`; `ai_live` false |
| Provider timeout | 3 attempts, then `AI_TIMEOUT` |
| Provider unavailable | 3 responses of HTTP 503, then `AI_UNAVAILABLE` |
| Retry exhaustion | the timeout and unavailable cases stopped at 3 attempts |
| Manual fallback | preparation remained unsubmitted |
| Usage | token counts recorded on the successful synthetic response |
| Cost | `cost_usd` null and `cost_recorded` false; no price table exists |

The gateway does not approve, submit, or bypass candidate or Internal Agent authorization. `not_submitted` stayed true.

## 5. Resume integrity and authorization

The preparation test confirmed:

- Original resume bytes were unchanged.
- The generated PDF is a different resume row.
- Extracted PDF text contains the stored skill `Python` and does not contain an unsupported skill.
- Resume metadata stores the preparation id and the final version.
- Another candidate receives 404 for the generated resume.
- API payloads do not include the storage path.

Assigned-agent download remains behind the current assignment check. Unassigned agents are denied by that assignment check. Storage credentials are not returned.

## 6. Browser walkthrough

Local synthetic accounts were used. No employer was contacted.

1. Candidate `phase103.candidate@example.com` selected catalogue job `Phase103 Platform Engineer`.
2. The candidate created preparation `309c117c-2062-4859-8e96-a8afa739bbba`.
3. The generated resume text showed the stored skill and employment, with provider `manual` and Live AI `no`.
4. The candidate answered the required questions, approved version 1, and sent it for Internal Agent review. Status: `agent review pending`. Submission authorized: no.
5. Assigned agent `phase103.agent@example.com` requested a correction. The API decision returned 200.
6. The candidate prepared an updated package. The page then showed version 3 because Prepare was issued twice. Version 1 was shown as `invalidated by a later edit`. Version 3 was current.
7. The candidate approved version 3 and sent it again.
8. The assigned agent approved version 3. The page showed `Submitted: no`.
9. Super Admin `phase103.admin@example.com` opened Preparation monitor: Total 2, Submitted 0, Failures 0, Manual or AI unavailable 2, Invalidated approvals 0, Live AI results 0. The monitor does not show answers, documents, or internal notes. The recent audit includes `agent_approved`.

Invalidated approvals is 0 because the current version is approved. The earlier approval remains invalidated in history.

## 7. Domain and regression

`publicsuffixlist==1.1.2.20261130` was installed. Domain classification was not weakened.

Alembic logging no longer disables existing application loggers, so the hostname audit log remains visible after a migration test.

Command:

`pytest backend/tests/test_application_preparation.py backend/tests/test_admin_domains.py backend/tests/test_domain_names.py backend/tests/test_hostname_resolver.py backend/tests/test_tenant_enforcement.py backend/tests/test_auth_api.py backend/tests/test_browser_executions.py backend/tests/test_discovery_hardening.py backend/tests/test_resumes_api.py backend/tests/test_models.py -q --tb=line`

Result: 186 passed, exit 0. This covers domain administration, Public Suffix List classification, hostname resolution, tenant enforcement, authentication, candidate and Internal Agent authorization, browser execution foundation, discovery security, resume APIs, application preparation, and model checks.

Frontend: `npx tsc --noEmit` and `npm run build` exited 0. The existing large-chunk warning remains.

## 8. Feature flags

| Flag | State |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | false |
| `BROWSER_WORKERS_ENABLED` | false |
| `TENANT_ENFORCEMENT` | false |

No flag was changed. LinkedIn, Naukri, employers, and external job publishers were not contacted. No employer application was submitted.

## 9. Remaining limitations

- The full migration chain still fails on SQLite at historical revision `0040`.
- AI cost is not priced. Token counts are recorded only from the provider usage block.
- This phase did not make a live external AI call.
- The browser update produced version 3 because Prepare ran twice. Version 1 was invalidated and version 3 was approved by both the candidate and the assigned agent.
- The disposable PostgreSQL cluster was stopped. It is not the development database and it is not a production deployment.
- The application remains not production-ready.

Phase 11 has not been started.
