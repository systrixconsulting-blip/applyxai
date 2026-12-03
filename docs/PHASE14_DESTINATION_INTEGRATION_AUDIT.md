# Phase 14 — Authorized destination integration audit

**Status:** IMPLEMENTED AND VALIDATED
**Production readiness:** Not production-ready. No employer site was contacted. Phase 15 was not started.

## 1. Initial architecture audit

The inspection is in `docs/PHASE14_DESTINATION_INTEGRATION_ARCHITECTURE_AUDIT.md`. Phase 13 remains the only execution state machine. Destination rows already existed as a hostname and one capability. They did not record provider permission, and an operator note could not be distinguished from provider verification.

## 2. Destination registry changes

`application_destinations` now stores display name, integration method, provider name, permission status, terms reference, approved operations, data categories, credential and OAuth requirements, human-intervention support, retention, review date, enablement, last validation, and rate limit. Credential values are not on this row. `credential_configured` is only a boolean.

Migration `0052` keeps the existing hosts. `mock.applyxai.test` stays the local mock and is marked approved and enabled because it was already the only executable test destination. `linkedin.com` and `naukri.com` are `rejected`, capability `blocked`, and disabled.

## 3. Provider authorization workflow

Super-admin actions register, record operator evidence, record provider evidence, approve, reject, suspend, expire, and reinstate. Evidence recording sets `operator_recorded` and the public record says that is not provider verification. Approval is refused from `pending_review`. Reinstatement returns a destination to `pending_review` and does not approve it. LinkedIn and Naukri cannot be approved. Every action writes `application_destination_reviews`.

Non-mock approval does not enable execution. `DESTINATION_INTEGRATIONS_ENABLED` remains false.

## 4. Adapter architecture

`destination_adapters` declares operations. The local mock adapter can validate and prepare the mock host only. It returns `status_changed: false` and `external_contact: false`. Official API, employer API, portal, OAuth, and authorized-browser adapters refuse to run. The orchestrator calls `assert_executable` before mock dispatch and does not let the adapter write request status.

## 5. Credential handling

`application_destination_credentials` stores a Fernet ciphertext scoped to one destination and one candidate. API status returns configured, scope, and expiry only. OTP scopes are rejected. A second candidate does not see the first candidate's credential. The mock run does not decrypt it.

## 6. Candidate authorization integration

Phase 11 authorization is unchanged and still required. Preflight now also requires an approved, enabled, unexpired destination whose operation list includes `prepare_application`. The authorization payload adds integration method, permission status, and data categories. Agent approval still does not grant submission authorization.

## 7. Data privacy controls

Destination rows declare data categories. Staff execution views still omit answers. Review notes reject password, OTP, secret, and token text. The admin destination list shows permission and credential presence, not secret values.

## 8. Submission and reconciliation design

Live `submit_application` is not implemented. Mock success remains `submission_pending_confirmation` with `simulated_confirmation`. It is not `submitted`. An uncertain mock result still raises `REVIEW_REQUIRED` on retry. A missing provider receipt is not treated as success.

## 9. PostgreSQL migration results

Disposable PostgreSQL 18 on port 5433:

- Upgrade `0051` to `0052`, downgrade to `0051`, and upgrade to `0052` all succeeded.
- Jobs remained 11, including the title `Keep me`. Execution events remained 4.
- After the final upgrade: `linkedin.com` rejected and disabled, `naukri.com` rejected and disabled, `mock.applyxai.test` approved and enabled.
- The cluster needed empty `pg_logical` directories restored before it would start after an interrupted shutdown. Port 5432 was not modified. The disposable cluster was stopped.

Development SQLite is at `0052` and was not downgraded. It has the same three destination permission rows.

## 10. Security tests

`backend/tests/test_destination_integration.py`: 3 passed. Covered unapproved, suspended, expired, and missing-operation denial; LinkedIn and Naukri rejection; pending review cannot approve itself; operator evidence is not shown as provider verification; an approved non-mock destination stays disabled and cannot execute; the adapter does not change execution status; credential status omits ciphertext and is candidate-scoped.

## 11. Regression results

| Suite | Command | Passed | Failed | Skipped | Exit |
| --- | --- | --- | --- | --- | --- |
| Phase 8 browser | `pytest backend/tests/test_browser_executions.py -q --tb=line` | 6 | 0 | 0 | 0 |
| Phase 9.1 discovery security | `pytest backend/tests/test_discovery_hardening.py -q --tb=line` | 8 | 0 | 0 | 0 |
| Phase 9 discovery | `pytest backend/tests/test_job_discovery.py -q --tb=line` | 6 | 0 | 0 | 0 |
| Phase 10 preparation | `pytest backend/tests/test_application_preparation.py -q --tb=line` | 11 | 0 | 0 | 0 |
| Phase 11 and 13 execution | `pytest backend/tests/test_application_execution.py -q --tb=line` | 8 | 0 | 0 | 0 |
| Phase 12 Playwright | `pytest backend/tests/test_playwright_runtime.py -q --tb=line` | 9 | 0 | 0 | 0 |
| Phase 13.1 cancellation | `pytest backend/tests/test_execution_cancellation.py -q --tb=line` | 7 | 0 | 0 | 0 |
| Phase 14 destinations | `pytest backend/tests/test_destination_integration.py -q --tb=line` | 3 | 0 | 0 | 0 |

The execution, Playwright, cancellation, and destination files were run together: 27 passed, exit 0.

## 12. Frontend verification

`npm run typecheck` passed. The super-admin execution monitor, signed in as the local phase-10.3 admin, shows LinkedIn and Naukri as blocked and rejected, disabled, with no credentials. The local mock is `local_mock`, approved, and enabled. Simulated confirmations stay separate from employer-confirmed submissions. Playwright runtime and browser workers are off.

## 13. Feature flag states

All remain false: `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, and `DESTINATION_INTEGRATIONS_ENABLED`.

## 14. Remaining limitations

Official API, employer API, portal, OAuth, and authorized-browser adapters do not call providers. Approval of those methods does not enable them. There is no live rate-limit client, token refresh, or provider receipt reconciliation. Browser capacity was not retested. The candidate authorization screen gained the new fields; the live browser session remained the super admin, so that screen was not clicked in this session.

## 15. Production blockers

- Real employer submission is disabled.
- LinkedIn and Naukri automation are not implemented and those destinations stay rejected.
- No provider credential is authorized for a live API.
- Destination integrations, Playwright, browser workers, discovery, and tenant enforcement stay off.
- `submitted` is still not written by the mock path.
- Phase 15 was not started.
