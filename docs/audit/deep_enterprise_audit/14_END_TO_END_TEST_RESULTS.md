# 14 — End-to-end test results

**Audit date:** 2026-12-01  
**Principle:** Only documented runs with exact commands — nothing invented.

---

## Backend pytest (enterprise bundle)

```powershell
cd c:\xampp\htdocs\applyxainew
$env:PYTHONPATH="."
$env:APP_ENV="test"
python -m pytest `
  backend/tests/test_auth_api.py `
  backend/tests/test_isolation.py `
  backend/tests/test_monetization_phase1.py `
  backend/tests/test_billing_api.py `
  backend/tests/test_agent_connect.py `
  backend/tests/test_security.py `
  backend/tests/test_institute_partner.py `
  backend/tests/test_admin_api.py `
  backend/tests/test_automation_api.py `
  backend/tests/test_plans_api.py `
  --tb=no
```

| Result | Duration |
|--------|----------|
| **168 passed**, 2 warnings | ~97s |

---

## Backend pytest (full tree — not used for GO decision)

```powershell
python -m pytest backend/tests -q --tb=no
```

| Result | Note |
|--------|------|
| **Many ERRORS + 15 FAILED** | Default shell env; **not** `APP_ENV=test`. Conflicts with local `.env` / settings. |

**Authoritative regression:** CI sets `APP_ENV=test` for full `backend/tests` (`.github/workflows/ci.yml`).

---

## Frontend vitest

```powershell
cd frontend
npm test -- --run
```

| Result | Duration |
|--------|----------|
| **152 passed** | ~31s |

---

## Playwright e2e

```powershell
# frontend/e2e/smoke.spec.ts
# Requires E2E_EMAIL and E2E_PASSWORD
```

| Result |
|--------|
| **NOT RUN** — credentials not available in audit environment |

Spec covers: login → `/app` → Home, Applications, Jobs, Automation.

---

## Root engine tests

```powershell
python -m pytest tests/test_naukri_apply_loop.py tests/test_challenges.py
```

| Result |
|--------|
| **Collection ERROR** — PYTHONPATH/module layout; use CI `engine` job pattern |

---

## Production smoke

```bash
BASE_URL=https://applyxai.com ./scripts/smoke_production.sh
```

Via `verify_ec2_ops.ps1`: **Smoke OK**

---

## Monetization regression (documented prior)

`docs/monetization/PHASE_1_REGRESSION_TEST_REPORT.md` — cite **70 passed** historical bundle; this audit extended staff tests → **11** in `test_monetization_phase1.py` (included in 168 bundle).

---

## Summary table

| Suite | Executed | Pass |
|-------|----------|------|
| Enterprise pytest bundle | Yes | 168 |
| Full backend pytest | Yes (flawed env) | Unreliable |
| Vitest | Yes | 152 |
| Playwright | No | — |
| Production smoke | Yes (remote) | OK |