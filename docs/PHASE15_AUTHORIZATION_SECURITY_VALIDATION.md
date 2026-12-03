# Phase 15 — Authorization and tenant validation

`TENANT_ENFORCEMENT` stayed false. The feature-flagged tests in `backend/tests/test_tenant_enforcement.py` turn the flag on inside the test process only.

Existing enforcement, which this phase did not replace:

- Platform admin routes use `require_admin` and `require_platform_host`.
- Resume download uses `resume_service.get_resume` for the authenticated user.
- Execution authorization is stored per candidate, job, resume, and destination. An agent cannot create that authorization. The candidate statement is the existing Phase 11 text.
- Destination credentials are unique per destination, candidate, and scope. OTP scopes are rejected.
- Playwright navigation is loopback-only. LinkedIn and Naukri remain rejected and blocked.
- Admin execution counts keep simulated confirmation separate from employer-confirmed `submitted`.

The full backend run is the evidence for the tenant, isolation, resume, and execution modules. Counts are in the Phase 15 audit. A hosted cross-institute drill was not run because hosted staging is blocked.
