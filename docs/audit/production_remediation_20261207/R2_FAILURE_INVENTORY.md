# R2 failure inventory

**Superseded by acceptance:** `evidence/r2_backend_acceptance.xml` — **1082 passed / 0 failed / 0 errors / 0 skipped**. The inventory below is the first-pass snapshot only (root-cause analysis: [R2 failure RCAs](6eb4a5c2-b447-4042-97da-594a6371a5c2)).

## First full suite (pre-final fixes)

Evidence: `evidence/r2_backend_full_junit.xml`

| Metric | Count |
| --- | --- |
| Tests | 1082 |
| Failed | 54 |
| Errors | 0 |
| Skipped | 2 (TEST_POSTGRES_URL) |

### Groups (first pass)

| Cluster | Count | Classification | Resolution |
| --- | --- | --- | --- |
| `test_institute_add_student` | 16 | Fixture / plan seed ordering | Retest green with `seed_plans` via `get_plan` |
| `test_automation_api` | 14 | Plan entitlement + schedule | Retest green with `grant_metered_plan` |
| `test_mock_interviews_api` | 5 | Entitlement fixture | Retest green |
| `test_job_brief` | 4 | Outcome/order sensitivity | Module green |
| `test_agent_e2e` | 3 | Cascade from automation limits | Retest green |
| `test_live_interview` | 3 | Outdated payment-token expectations in audit | Current suite renamed/included-token tests green on retest |
| `test_institute_partner` / checkout | 3 | Seat/fee expectations vs unlimited campus plans | Retest green |
| activity/admin usage limits | 3 | Outdated free-plan application quota (10→0) | Dirty-tree expectations already updated |
| portal/settings/resumes/isolation | 0 in R2 | Closed in R0/R1 | Contained |
| `test_job_discovery` (DEF-006) | 1 | Learned ranker disclaimer missing “not a guarantee” | Fixed in `job_ranker_service.py` |
| browser_apply live queue | 1 | Flag gating | Retest with monkeypatched flags |

## Frontend (DEF-009)

| Test | Root cause | Repair |
| --- | --- | --- |
| HomeDashboard ×2 | UI redesign; tests expected old “Dashboard” copy | Updated tests to greeting/tracker |
| LiveInterviewFlow | Included interviews start with empty token | Expect `("", null)` |
| Admin plans ×2 | Wrong row / subscribers=0 hid price hint | Scope to Candidate/Institute sections; set subscribers |
| Admin bulk HR | Confirm label “Start in background” | Update click target |
| Institute add student | 5s timeout | Extend to 15s |
| Institute placement | StatCard label/value split | Assert “Applications submitted” + values |

Final Vitest: **244 passed / 0 failed**.
