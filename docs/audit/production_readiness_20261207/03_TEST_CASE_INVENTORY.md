# Test case inventory — PR-20261207

## Automated suites available

| Suite | Location | Approx size | Used in this audit |
|-------|----------|------------:|--------------------|
| Backend pytest | `backend/tests/` | 121 `test_*.py` | Yes — core bundle + full suite attempt |
| Frontend Vitest | `frontend/src/**/*.test.*` | 47 files / 244 tests | Yes — full `npm test -- --run` |
| Frontend Playwright e2e | `frontend/e2e/smoke.spec.ts` | 1 file | **NOT RUN** this audit (browser e2e not executed) |
| Root automation tests | `tests/` | ~35 `test_*.py` | **NOT RUN** this audit |

## Core backend bundle (executed)

Command (redacted env):

```text
APP_ENV=test JOB_DISCOVERY_ENABLED=false DESTINATION_INTEGRATIONS_ENABLED=false
PLAYWRIGHT_RUNTIME_ENABLED=false ENABLE_NAUKRI=false JOB_RANKER_ENABLED=true
pytest backend/tests/test_auth_api.py test_isolation.py test_job_ranker.py
  test_job_signup.py test_jobs_marketplace.py test_destination_integration.py
  test_job_discovery.py test_resumes_api.py test_billing_api.py
  test_monetization_phase1.py test_orders_checkout_v2.py test_no_login_auto_apply.py
  -q --tb=line
```

Evidence: `_pytest_backend_core.txt` — **16 FAILED** (isolation, discovery matching, resumes×14)

## Frontend Vitest (executed)

```text
cd frontend && npm test -- --run
```

Evidence: `_vitest.txt` — **Test Files 4 failed | 43 passed**; **Tests 8 failed | 236 passed (244)**

## Not executed (explicit)

| Area | Reason |
|------|--------|
| Playwright browser e2e | Time/isolation; smoke file exists but not run |
| Root `tests/` automation | Engine path / Chrome dependencies; prior audits note collection issues |
| Live load 10–500 users | Docker/Redis/PG isolation **BLOCKED** |
| Live LinkedIn/Naukri signup/apply | Would submit/create real accounts — forbidden |
| Production host security scan | Out of scope unless authorized; local auth/isolation tests only |
| Coverage HTML (`pytest --cov`) | Full suite runtime; junit attempt recorded separately when complete |
