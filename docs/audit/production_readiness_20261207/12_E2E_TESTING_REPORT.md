# End-to-end testing report — PR-20261207

## Executed

| Journey | Method | Result |
|---------|--------|--------|
| Register→verify→login (API) | pytest `make_user` / auth suites | Covered in auth tests (core bundle) |
| Marketplace search + dismiss | `test_jobs_marketplace.py` | **PASS** |
| Destination LI registration | updated destination tests | **PASS** |
| Browser Playwright smoke (`frontend/e2e`) | — | **NOT RUN** |
| Full candidate UI journey | — | **NOT RUN** |
| Sandbox application submit via Playwright worker | fixture tests exist | **NOT re-run** in core bundle; full suite pending |
| Real job board apply | Forbidden | **NOT RUN** (correct) |

## Classification

**PARTIAL.** API-level fragments PASS/FAIL as noted; full browser candidate journey **NOT TESTED**.
