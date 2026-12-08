# Backend testing report — PR-20261207

## Commands executed

1. Core bundle (see `03_TEST_CASE_INVENTORY.md`) → evidence `_pytest_backend_core.txt`  
2. Full `backend/tests` excluding `test_playwright_runtime.py` with `APP_ENV=test` → evidence `_pytest_backend_full.txt` / junit when complete

## Core bundle results (completed)

| Metric | Value |
|--------|------:|
| Failures listed | **16** |
| Notable passes | auth, job_ranker, job_signup, marketplace, destination (updated), billing, monetization phase1, orders checkout v2 (flag-off paths), no_login_auto_apply |

### Failures (actual)

| Test | Observation |
|------|-------------|
| `test_isolation.py::test_resumes_are_private` | `KeyError: 'data'` — response shape / error path |
| `test_job_discovery.py::test_matching_authorization_and_catalogue` | `assert False` at L220 |
| `test_resumes_api.py` (14 cases) | Upload/reject paths return **`PLAN_LIMIT_REACHED`** (“plan allows **0** new resumes per month”) instead of expected 201/413/validation |

## Interpretation

- Resume plan seeding in test DB appears broken or free plan now has `resumes_per_month=0` — **P0/P1 product + test defect**.
- Isolation privacy test regression is **P0** until re-verified (may be cascading from resume limit error).
- Discovery matching authorization assert failure is **P1**.

## Full suite (excluding `test_playwright_runtime.py`) — junit parsed

Evidence: `_pytest_backend_full.junit.xml` (+ `_pytest_backend_full.txt`)

| Metric | Value |
|--------|------:|
| Tests | **1058** |
| Passed | **979** |
| Failures | **54** |
| Errors | **23** |
| Skipped | **2** |
| Wall time | **~676 s** |

Additional failure clusters beyond the core bundle: settings defaults, portal LinkedIn allowlist, automation_api, agent_e2e, mock/live interviews, activity/usage, admin detail, job_brief auto-apply cases.

## Coverage

Formal `--cov` HTML was **not** completed in this audit window. Suite file count: **121** backend `test_*.py`. Gaps called out in backlog remain (partner `recent_*`, some Vitest pages).

## Mock vs live

All pytest runs used in-memory SQLite and mocked/mail-outbox fixtures — **mock/sandbox**. No real PSP, SMTP, or board submit.
