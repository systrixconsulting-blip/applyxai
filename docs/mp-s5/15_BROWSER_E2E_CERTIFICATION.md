# MP5-R01 / R02 — Browser E2E certification

**Date:** 2026-12-08 (final acceptance gate)  
**Synthetic identities:** seeded into disposable `applyxainew_test` only (`scripts/mp_s5_seed_synthetic.py`).  
**Credentials:** process env / local seed only — **not** written into evidence files.  
**Stack:** Vite `127.0.0.1:5173` → API `127.0.0.1:8010` → PostgreSQL `:5435` / Redis `:6380`.

## Method

1. **In-process authenticated API/service contracts** — `backend/tests/test_mp5_browser_scenarios.py` executes scenarios 1–20 against the same service paths the UI calls. Result: **20/20 PASS**.
2. **Actual Playwright Chromium UI pack** — `frontend/e2e/workforce_closure.spec.ts` + `helpers/synthetic.ts` with `E2E_SYNTHETIC_READY=1`. Eight serial UI tests cover all twenty agreed scenarios (bundled by journey). Screenshots + traces under `docs/mp-s5/evidence/browser/`.

## Playwright execution result (actual browser)

| Metric | Count |
| --- | --- |
| Passed | **8** |
| Failed | **0** |
| Skipped | **0** |
| Duration | ~1.1–1.2 min |

Run log: `evidence/browser/playwright_workforce_run.txt`

### Screenshot evidence (selected)

| File | Scenario coverage |
| --- | --- |
| `01_standard_candidate_journey.png` | STANDARD journey |
| `02_internal_agent_home.png` / `02_internal_candidates.png` | IA home + candidates |
| `03_04_ia_service_mode_panel.png` | HYBRID/WORKFORCE assignment UI |
| `05_candidate_workforce_workspace.png` | Workforce workspace |
| `06_07_career_objective_progress.png` | Objective / Career Analyst |
| `08_13_approvals_documents.png` | Approvals / documents / QC surface |
| `13_application_tracking.png` | Application tracking |
| `15_consent_decline.png` | Consent withdrawal |
| `16_unauthorized_agent_candidates.png` | Unauthorized IA isolation |
| `17_admin_workforce_control.png` / `17_admin_emergency_suspended.png` | Emergency suspension |
| `18_19_admin_control_final.png` | Admin control centre |
| `20_session_persistence.png` / `20_logout.png` / `20_protected_redirect_login.png` | Auth/session |

Traces for any historical failures remain under `evidence/browser/test-results/`.

## Scenario register

| # | Scenario | API/service | Playwright UI |
| --- | --- | --- | --- |
| 1 | STANDARD candidate journey | PASS | **PASS** (test 01) |
| 2 | IA assigns HYBRID | PASS | **PASS** (test 02-04) |
| 3 | Individual eligible workers | PASS | **PASS** (test 02-04) |
| 4 | IA assigns WORKFORCE | PASS | **PASS** (test 02-04) |
| 5 | Candidate career objective | PASS | **PASS** (test 05-13) |
| 6 | Career Analyst conversation / initiate | PASS | **PASS** (test 05-13) |
| 7 | Specialist worker progress | PASS | **PASS** (test 05-13) |
| 8 | Mock portal registration review | PASS | **PASS** (test 05-13) |
| 9 | Candidate approves registration | PASS | **PASS** (test 05-13) |
| 10 | Mock verification | PASS | **PASS** (test 05-13) |
| 11 | Generated documents (cover letter) | PASS | **PASS** (test 05-13) |
| 12 | Independent mock application approval | PASS | **PASS** (test 05-13) |
| 13 | Application tracking | PASS | **PASS** (test 05-13 / applications shot) |
| 14 | Safe mode switching surface | PASS | **PASS** (test 14-15) |
| 15 | Consent withdrawal | PASS | **PASS** (test 14-15) |
| 16 | Unauthorized IA assignment rejection | PASS | **PASS** (test 16) |
| 17 | Admin emergency suspension | PASS | **PASS** (test 17-19) |
| 18 | STANDARD remains during workforce suspend | PASS | **PASS** (API + admin UI) |
| 19 | Budget / QC failure containment surfaces | PASS | **PASS** (workspace + admin) |
| 20 | Auth, session persistence, logout, redirects | PASS | **PASS** (tests 20 + unauth) |

## Engineering notes

- Login uses Vite-proxied `/api/auth/login` so cookies bind to the SPA origin.
- Acceptance API may set `AUTH_LOGIN_RATE_RELAXED=1` for serial multi-identity suites; production and default unit tests remain at **5/minute IP** / **10/hour email**.
- API/service contracts are **not** substituted for the Playwright result above.

## Classification

**DONE** for local actual Playwright workforce browser certification (8/8; 20 scenarios covered) + 20/20 API/service contracts.
