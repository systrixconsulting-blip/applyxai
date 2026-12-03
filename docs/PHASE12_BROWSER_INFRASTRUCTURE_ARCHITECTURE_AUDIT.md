# Phase 12 — Browser infrastructure architecture audit

**Status:** Inspection complete. Validation is recorded in `PHASE12_BROWSER_INFRASTRUCTURE_AUDIT.md`.
**Production readiness:** Not assumed.

## 1. Existing reusable infrastructure

Phase 8 already has durable tables and a claim protocol:

- `browser_executions` stores queue status, `lease_owner`, `lease_expires_at`, cancel flag, attempt count, and `outcome_uncertain`.
- `browser_workers` stores name, state, heartbeat, `max_concurrent`, and `current_load`.
- `browser_execution_events`, `browser_credentials` (Fernet ciphertext), `browser_consents`, and `browser_interventions` exist from Alembic `0043`.
- `claim_next` is an atomic conditional update. It returns immediately when `BROWSER_WORKERS_ENABLED` is false.
- `recover` returns a lost lease to `retrying` unless `external_submitted` is set, in which case it stops and marks the outcome uncertain.
- Celery task `applyxai.recover_browser_executions` calls that recovery and also returns immediately while the flag is false. The broker is Redis. Redis is not the execution record.

Phase 11 is the authorization authority:

- `application_execution_authorizations` is candidate-granted, version-specific, and can be revoked, expired, or consumed.
- `application_execution_requests` is the execution record. `submitted` requires a server-generated confirmation. Uncertain outcomes do not retry.
- `application_execution_attempts` records the worker name and result. It has no lease expiry.
- `browser_execution_id` on the request is a nullable foreign key and stays null for the Phase 11 mock path.
- `application_destinations` allow-lists hosts. `mock.applyxai.test` is mock-only. `linkedin.com` and `naukri.com` are blocked.
- `run_mock` uses `browser_isolation`, an in-process dictionary of cookies and storage. It does not launch a browser and does not call `claim_next`.

Encryption is `platform_settings_service.encrypt_secret` / `decrypt_secret`. The key is a SHA-256 digest of `SECRET_KEY` or `JWT_SECRET`, wrapped as a Fernet key. Ciphertext is what `browser_credentials` stores. Decryption returns an empty string on a bad token. The helper was built for SMTP and platform secrets. It is acceptable for at-rest browser secrets only if plaintext never enters logs, API responses, or events. It is not a dedicated key-management service.

Alembic head at the start of this phase is `0048`. Development SQLite is already at `0048`. Disposable PostgreSQL for Phase 11 was the temporary cluster on port `5433`, not the service on port `5432`.

## 2. Existing limitations

- `browser_isolation.py` is process-local. It cannot prove cookie or storage isolation across processes, and it is not Playwright.
- `claim_next` and the Celery recovery task are hard-gated by `BROWSER_WORKERS_ENABLED`. That flag must stay false. Turning it on to reach the old claim path would also enable a worker that does not check Phase 11 authorization.
- `create_execution` requires `browser_consents`. That consent is not Phase 11 submission authorization. Reusing that create path would blur the two.
- Phase 11 requests have no lease expiry, so a crashed mock caller cannot be recovered from the database.
- Celery plus Redis can signal work, but a lost Redis message is not a durable execution record. The database already is.
- No Playwright package is pinned for the API, and no local mock site exists.
- There is no separate runtime flag. The only browser flag is the one this phase must leave false.

## 3. Proposed browser architecture

Keep Phase 11 requests as the authoritative execution record. Keep Phase 8 tables. Do not add a second queue table.

Add a Playwright runtime behind a new default-off flag, `PLAYWRIGHT_RUNTIME_ENABLED`.

| Component | Responsibility |
| --- | --- |
| Browser controller | Validates the Phase 11 authorization, destination, cancellation, and lease before a worker acts. Records results. Recovers expired leases. |
| Browser worker | A separate OS process. Registers on `browser_workers`, heartbeats, claims one Phase 11 request, runs the runtime, and exits or loops. It does not grant authorization. |
| Browser runtime | Launches Chromium through Playwright, creates one context per execution, navigates only to a loopback mock, and closes the context. |

`claim_next` stays gated by `BROWSER_WORKERS_ENABLED`. The Playwright worker uses its own conditional update on `application_execution_requests` and does not call `claim_next`. That split is required because the existing claim path is tied to a different consent model and to a flag that cannot be enabled.

The worker does not navigate to `job.job_url`. It navigates to a loopback base URL only when the destination row is `mock.applyxai.test`, `authorized_browser`, and `mock_only`. Any other host, including LinkedIn and Naukri, is refused before launch.

A confirmation page on the mock site is recorded as a simulated confirmation. It does not set the Phase 11 request to `submitted` and does not write `applications`.

## 4. Worker lifecycle

1. Process starts only when `PLAYWRIGHT_RUNTIME_ENABLED` is true.
2. Register or refresh a `browser_workers` row with process id, engine, and versions.
3. Heartbeat updates `last_heartbeat_at`.
4. Claim is one conditional update: status is `queued`, lease owner is empty, authorization still matches.
5. Heartbeat extends `lease_expires_at` while the context is open.
6. Before the simulated confirmation is recorded, the worker re-reads authorization, cancellation, and lease ownership.
7. A lost lease aborts. The worker must not write a confirmation after that.
8. Shutdown sets the worker to `draining` and closes open contexts.
9. Recovery, run by a later worker or the controller, sees an expired lease. If navigation had not started, the request returns to `queued` within the attempt limit. If navigation had started, the request stays uncertain and is not retried into `submitted`.

Celery is not given a new execution task. The existing recovery task remains a no-op while `BROWSER_WORKERS_ENABLED` is false. Durable ownership lives in PostgreSQL or the development SQLite file, not in Redis.

## 5. Browser isolation model

Each execution calls `browser.new_context()`. Contexts do not share a user data directory. Cookies, local storage, session storage, and downloads belong to that context. The context is closed on success, failure, cancellation, intervention pause that ends the process, and worker shutdown. A worker may keep one browser process and must still create a new context per execution. The Phase 8 dictionary remains for the old mock path and is not described as browser isolation.

## 6. Database changes

Alembic `0049` adds columns only:

- On `application_execution_requests`: `lease_owner`, `lease_expires_at`, `simulated_confirmation`.
- On `application_execution_attempts`: `heartbeat_at`, `lease_token`.
- On `browser_workers`: `process_id`, `runtime_engine`, `runtime_version`, `browser_version`, `failure_count`, `crashed_at`.

Browser lifecycle text (`browser_starting`, `context_created`, `navigating`, `executing`, `resuming`, `lease_expired`, `worker_lost`, and the existing failure words) is stored on the attempt status and on execution events. The Phase 11 request status check constraint is not widened. `submitted` remains the Phase 11 confirmation state.

## 7. Security boundaries

- The worker receives a request id from the database claim, not a candidate id from an untrusted payload.
- Authorization, version, resume, job, and destination are rechecked before the simulated confirmation.
- Revocation sets `cancel_requested` or cancels a queued row through the Phase 11 service. The worker polls that flag and closes the context. Queue cancellation is not treated as proof that a live context has stopped.
- Mock pages may show a synthetic challenge. The worker pauses. Resolution is the existing `human_confirmed` token. OTP text is not stored or logged.
- Screenshots and traces stay off unless `PLAYWRIGHT_SCREENSHOTS_ENABLED` is set. It defaults false.
- Credential ciphertext continues to use the Fernet helper. Playwright tests in this phase do not need a candidate password. Responses and events must not contain plaintext.
- Navigation allow-list is loopback plus the mock destination row.

## 8. Resource requirements

Configurable limits, with small defaults:

- one browser process
- one context per worker
- one active execution per candidate
- navigation timeout 10 seconds
- execution timeout 60 seconds
- download cap 1 MB
- screenshots off

Measured local concurrency will be reported from the machine that runs the test. A one-browser result is not a 500-session claim.

System needs: Windows, the installed Playwright Python package, and a Chromium build downloaded by Playwright. Package installation alone is not evidence that a browser launched.

## 9. Deployment requirements

- `PLAYWRIGHT_RUNTIME_ENABLED` defaults false.
- `BROWSER_WORKERS_ENABLED`, `JOB_DISCOVERY_ENABLED`, and `TENANT_ENFORCEMENT` stay false.
- The worker command is a separate process from Uvicorn.
- No production host, production database, or port `5432` cluster is changed.
- Mock pages bind to `127.0.0.1` only.

## 10. Implementation sequence

1. This audit.
2. Pin and install Playwright, then prove a loopback launch.
3. Context isolation.
4. Worker process, registration, and heartbeat.
5. Lease claim and recovery on the Phase 11 request.
6. Authorization, cancellation, and revocation checks.
7. Synthetic intervention pause and resume.
8. Resource limits and evidence redaction.
9. Admin worker status on the existing execution monitor.
10. PostgreSQL `0049` upgrade, downgrade, and concurrent claims.
11. Crash and performance measurements.
12. Final audit.

Phase 13 does not start.
