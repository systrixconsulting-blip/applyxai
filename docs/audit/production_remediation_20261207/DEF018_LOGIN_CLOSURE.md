# DEF-018 Login Closure

**Decision:** **CLOSED** (test defect / evidence misclassification — not an application bootstrap failure)  
**Date:** 2026-12-08  
**Baseline commit:** `3763362`  
**Evidence:** `evidence/r2_browser_def018_closure.txt`, `evidence/browser/`, prior error-context under `evidence/browser/test-results/.../error-context.md`

## Reported symptom

R2 public smoke reported `/login` stuck on “Loading…”, blocking authenticated browser journeys (DEF-018).

## Actual root cause

Playwright assertion used a compound locator:

```ts
email.or(heading).or(page.getByText(/career workspace/i))
```

On a healthy login page this matched **three** simultaneous nodes (`Welcome back` heading, “Sign in to your career workspace” copy, and `#ax-login-email`). `expect(...).toBeVisible()` in strict mode then failed. The accessibility snapshot in the failure artifact already showed a fully interactive form (email, password, Sign In).

No React hydration hang, API base-URL failure, session bootstrap loop, CORS failure, or route-guard deadlock was present in that evidence.

## Repair

- Tightened `frontend/e2e/r2_public_smoke.spec.ts` to assert `#ax-login-email`, welcome heading, password field, and Sign In button explicitly.
- Extended `frontend/e2e/r2_candidate_journey.spec.ts` with invalid login, valid login, refresh persistence, and mock-destination applications shell coverage.

## Closure verification (real browser)

| # | Journey | Result |
| --- | --- | --- |
| 1 | Public homepage | PASS |
| 2 | Login page rendering | PASS |
| 3 | Candidate registration page | PASS |
| 4 | Valid login → dashboard | PASS |
| 5 | Invalid login (error, stays on `/login`) | PASS |
| 6 | Candidate dashboard | PASS |
| 7 | Resume studio / upload-when-allowed | PASS |
| 8 | Job marketplace | PASS |
| 9 | Application management (shell; no live apply/payment) | PASS |
| 10 | Logout clears session | PASS |
| + | Authenticated navigation after refresh | PASS |

**Pack result:** **14 passed / 0 failed** (`evidence/r2_browser_def018_closure.txt`).

Unauthenticated redirects alone were **not** counted as complete authenticated journeys.
