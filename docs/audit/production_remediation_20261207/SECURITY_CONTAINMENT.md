# R0 — Security containment

## Intent

Fail-closed production and default configuration so unauthorized external side effects cannot occur via API, workers, schedulers, retries, or direct service calls.

## Controls implemented

1. **Config defaults** (`backend/app/core/config.py`): discovery, destination integrations, Playwright, Naukri enablement, and signup automation default **off**. New `ALLOW_LIVE_EXTERNAL_ACTIONS` and `JOB_SIGNUP_AUTOMATION_ENABLED`.
2. **Production Settings validation**: live flags or checkout v2 without `ALLOW_LIVE_EXTERNAL_ACTIONS` raise `ValidationError` at Settings construction.
3. **Startup runtime** (`startup_validation.py`): production refuses boot when live apply/signup flags are on without break-glass; reports `live_submission_enabled` honestly.
4. **Service boundary** (`external_actions.py`): `assert_destination_submit_allowed`, `assert_signup_automation_allowed`, `assert_discovery_schedule_allowed`.
5. **Execution path**: `request_execution` rejects `mode=playwright` when gates fail; `destination_is_live_browser` requires production break-glass.
6. **Browser apply workers**: `browser_apply_service`, LinkedIn / Naukri / Facebook apply services call submit gate before navigation.
7. **Signup automation**: `job_signup_service.enqueue` gated by `JOB_SIGNUP_AUTOMATION_ENABLED`.
8. **Browser pool allowlist**: LinkedIn/Naukri/Facebook/ATS live hosts blocked when flags off; unknown public hosts without approved portal raise `DESTINATION_BLOCKED` (fixed prior fail-open `pass`).
9. **Celery**: `discover_jobs` already no-ops when `JOB_DISCOVERY_ENABLED` is false.
10. **Monetization**: checkout v2 remains off; production blocks enablement without break-glass; Form F still unsigned.

## Tests

`backend/tests/test_external_actions_containment.py` + allowlist/runtime/settings regressions.

Evidence: `evidence/r0_r1_junit.xml` — **50 passed, 0 failed** (focused R0/R1 pack).

## Remaining limitations

- Dirty-tree / product tests outside this pack may still fail (see BACKEND_TEST_REPORT).
- Owner must keep production env files fail-closed; do not set `ALLOW_LIVE_EXTERNAL_ACTIONS` without governance.
- Read-only catalogue discovery remains separable from live submit (discovery flag independent).
