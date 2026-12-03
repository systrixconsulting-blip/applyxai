# Phase 8 — Central browser workers

**Classification:** IMPLEMENTED AND SECURITY-TESTED

This is a local execution foundation. It is not production-ready. Browser workers are off unless `BROWSER_WORKERS_ENABLED` is set. No Playwright browser was launched, no website was contacted, and no staging or production deployment was performed.

## 1. Initial architecture findings

Desktop job runs already live in `automation_jobs` and are executed by the candidate's desktop agent. Celery beat only reaps those runs and does other housekeeping. That queue allows one active run per user and does not have human-intervention, lease, or credential records.

Credential encryption already exists in `platform_settings_service.encrypt_secret` / `decrypt_secret` (Fernet derived from `SECRET_KEY` or `JWT_SECRET`). Internal Agent access already uses `staff_candidate_assignments` and `assert_candidate_assignment`. Phase 7 tenant enforcement remains behind `TENANT_ENFORCEMENT` and was not changed. Notifications already exist through `notification_service.notify`.

There is no existing central browser worker, isolated browser context, or candidate credential vault. Reusing `automation_jobs` for this would mix desktop applies with a different lifecycle, so browser executions are a separate durable table. Celery remains the only broker. The new beat task only recovers leases, and it returns immediately while workers are disabled.

## 2. Existing modules reused

- Fernet helpers in `backend/app/services/platform_settings_service.py`
- `staff_service.assert_candidate_assignment` and `active_membership`
- `notification_service.notify`
- Celery app in `backend/app/worker.py`
- Phase 7 `require_institute_member` for the institute execution list
- `require_admin` and `require_platform_host` for worker health

## 3. Files created and modified

Created:

- `backend/app/models/browser.py`
- `backend/app/services/browser_isolation.py`
- `backend/app/services/browser_execution_service.py`
- `backend/app/api/browser_executions.py`
- `backend/alembic/versions/20261202_0043_browser_executions.py`
- `backend/tests/test_browser_executions.py`
- `docs/PHASE8_CENTRAL_BROWSER_WORKERS_AUDIT.md`

Modified:

- `backend/app/core/config.py`
- `backend/app/models/__init__.py`
- `backend/app/main.py`
- `backend/app/api/institute.py`
- `backend/app/worker.py`
- `backend/tests/test_automation_api.py`
- `.env.example`

`TENANT_ENFORCEMENT` still defaults to false. No DNS, TLS, Nginx, or RLS changes were made.

## 4. Database changes and migration revision

Alembic revision `0043` revises `0042`. It creates:

- `browser_executions`
- `browser_workers`
- `browser_execution_events`
- `browser_credentials`
- `browser_consents`
- `browser_interventions`

Existing candidate and institute rows are not rewritten. Downgrade drops only these six tables. SQLite tests build the tables through `Base.metadata.create_all`. PostgreSQL was not migrated in this phase because no working production credentials were available. Do not treat the SQLite suite as proof of the PostgreSQL migration.

## 5. Queue architecture

Statuses are `queued`, `scheduled`, `starting`, `running`, `waiting_for_human`, `retrying`, `completed`, `failed`, `cancelled`, and `expired`.

A claim is a conditional update that requires the row to still be queued or retrying and to have an empty lease. The lease expires after `BROWSER_LEASE_SECONDS` (default 60). Recovery returns a lost lease to `retrying` until `BROWSER_MAX_ATTEMPTS`. If `external_submitted` is set, recovery marks `failed` with `uncertain_external` and does not queue another attempt. A timeout moves the row to `expired`. Cancellation of a queued row is immediate. Cancellation of a running row sets `cancel_requested` and the worker stops before completing. A draining worker does not claim. Idempotency keys are unique. The same key and actor returns the original row. A different actor receives 404.

Default concurrency is 1. The load test raised it to 4 only inside that test. That number is not a production target.

## 6. Browser isolation implementation

`browser_isolation` keeps one in-process context per execution id. Cookies, local storage, and session storage are separate dictionaries. Closing a context clears them and removes the entry. A second open for the same execution is rejected. No browser profile directory is shared. Playwright is not imported and no site is opened. The worker path opens a context, writes one execution-scoped cookie, and closes the context.

## 7. Credential security design

Passwords are stored as Fernet ciphertext on `browser_credentials`. List and create responses return the label and `configured: true`. Revocation replaces the ciphertext and sets `revoked_at`. `credential_for_execution` is the worker read path and writes an event with the label only. Logs drop messages that contain the words password, otp, cookie, authorization, or private key. There is no debug route that returns ciphertext or plaintext.

## 8. Agent authorization and tenant isolation

A candidate can queue work only after granting consent, and can revoke it. An Internal Agent must have an active `staff_candidate_assignments` row. The check runs at create time and again when a worker claims or starts the execution. A revoked assignment cancels the queued execution instead of starting it. Agents are not given institute membership or Super Admin rights.

An institute member can create or list executions only for an active assignment in the institute selected by `require_institute_member`. A client-supplied institute id on the public create body is not accepted. A candidate cannot stamp an institute onto their own execution. Another user reading an execution id gets 404. Worker health is Super Admin only and is refused on an institute host when tenant enforcement is on.

## 9. Human-in-the-loop implementation

`captcha`, `mfa`, `otp`, and `identity` move the execution to `waiting_for_human`, clear the lease, store a reason code, and notify the candidate through the existing notification helper. The OTP value is never accepted or stored. Resume requires the exact confirmation `human_confirmed` from a user who can already see the execution, and it rechecks authorization. An expired intervention moves the execution to `expired` and cannot resume. `website_prohibits` fails the execution, marks it non-retryable, and closes the context. Nothing in this phase solves a challenge or reads a mailbox.

## 10. API and UI changes

New routes:

- `POST /api/browser-executions/consent`
- `POST /api/browser-executions`
- `GET /api/browser-executions`
- `GET /api/browser-executions/{id}`
- `POST /api/browser-executions/{id}/cancel`
- `POST /api/browser-executions/{id}/resume`
- `GET|POST /api/browser-executions/credentials`
- `POST /api/browser-executions/credentials/{id}/revoke`
- `GET /api/institute/browser-executions`
- `GET /api/admin/browser-workers/health`

No candidate portal or agent portal was added. The existing automation page was not redesigned.

## 11. Security test results

```text
python -m pytest backend/tests/test_browser_executions.py -q --tb=line
```

6 tests passed. Exit code 0. They cover context isolation, credential isolation, agent denial and revocation, institute list separation, lease recovery, uncertain external outcomes, retry limit, timeout, cancellation, drain, human pause and expiry, secret redaction, and execution IDOR.

These are local SQLite tests. They are not staging or production evidence.

## 12. Regression test results

```text
python -m pytest backend/tests/test_automation_api.py backend/tests/test_worker_beat_schedule.py backend/tests/test_tenant_enforcement.py backend/tests/test_browser_executions.py -q --tb=line
```

`test_automation_api.py` was re-run after that expectation change: 21 passed, exit code 0.

```text
python -m pytest backend/tests/test_browser_executions.py backend/tests/test_worker_beat_schedule.py backend/tests/test_tenant_enforcement.py backend/tests/test_automation_api.py::test_celery_schedules_the_housekeeping_tasks -q --tb=line
```

That command finished at 100% with exit code 0: 6 browser tests, 5 beat tests, 11 tenant tests, and the updated schedule assertion.

`TENANT_ENFORCEMENT` was not turned on globally.

## 13. Load-test measurements

A local loop queued 8 executions and ran them with a test-only concurrency limit of 4. Completion took 0.0483 seconds on this workstation. No CPU or memory profiler was attached. Queue depth and completed counts were read back from the database. This does not measure browser processes, network sites, or horizontal scaling. The system is not described as scalable.

## 14. Rollback instructions

1. Set `BROWSER_WORKERS_ENABLED=false` and restart the API and Celery worker. Claims stop. Recovery returns 0.
2. To pause without a restart, call the service drain path for each worker name. Draining workers do not claim.
3. Interrupted rows stay in the database. With the flag on, lease recovery retries only rows that have not recorded an external submission.
4. Schema rollback, only if the new tables are unused: `alembic -c backend/alembic.ini downgrade 0042`. That drops the six new tables and does not delete users or institutes.
5. Revoke a credential with `POST /api/browser-executions/credentials/{id}/revoke`. Revoke consent with `POST /api/browser-executions/consent` and `{"granted": false}`.

## 15. Known limitations

Playwright is not integrated. Contexts are process-local, so they are not shared across machines and disappear when the process stops. There is no encrypted persistent browser profile. Credential plaintext is returned only to the worker function; a future Playwright driver must not log that return value. Average duration in the health payload is computed from at most 100 completed rows. PostgreSQL migration `0043` was not executed. Login-as and job-site connectors were not built.

## 16. Production readiness assessment

Not production-ready. Workers default to off. No staging host ran a browser. No production evidence exists. Passing these tests does not show that a real browser fleet can run safely.

Phase 9 was not started.
