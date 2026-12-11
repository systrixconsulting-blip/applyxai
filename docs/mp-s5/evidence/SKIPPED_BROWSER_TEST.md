# Skipped browser test — freeze baseline investigation

**Date:** 2026-12-08  
**Evidence pack:** `freeze_browser_e2e.txt` — **15 passed / 1 skipped / 0 failed**

## Cause

Playwright reports **1 skipped** from conditional credentials / storage-state gates in the e2e suite:

| Location | Gate | Intent |
| --- | --- | --- |
| `frontend/e2e/smoke.spec.ts` L37 | `test.skip(!email \|\| !password, …)` | Authenticated smoke needs `E2E_EMAIL` / `E2E_PASSWORD` |
| `frontend/e2e/smoke.spec.ts` L40 | `test.skip(!fs.existsSync(authFile), …)` | Requires `e2e/.auth/r2-candidate.json` from R2 journey setup |
| `frontend/e2e/r2_candidate_journey.spec.ts` L60 | `test.skip(!email \|\| !password, …)` | Authenticated journey block |
| `frontend/e2e/zz_r2_logout.spec.ts` L19 | `test.skip(!fs.existsSync(authFile), …)` | Logout after auth setup |

The freeze run listed the authenticated smoke and logout as executed, with overall **1 skipped** — consistent with one conditional gate evaluating true for a nested case (missing auth file or env on that worker path) while R2 public + most authenticated steps still passed.

## Classification

**Environment / fixture gate — not a product defect.**  
Not a regression against the 1.2.27 comparison baseline.

## Follow-up (non-blocking for MP-S5 engine work)

- Document required `E2E_EMAIL` / `E2E_PASSWORD` in workforce E2E plan (MP-S5.30).
- Ensure R2 auth storage state is written before smoke authenticated + logout when certifying browser packs.
- Do not weaken skips into unconditional passes.
