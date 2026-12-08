# Root cause analysis

## DEF-001 — Resume `PLAN_LIMIT_REACHED` (0/month)

| | |
| --- | --- |
| Severity | P0 |
| Root cause | `FREE_PLAN` in `backend/app/core/plans.py` set `resumes: 0` after commercial package rewrite. New candidates and tests without `give_plan` could not upload. |
| Not | Unlimited free usage; not a storage bug. |
| Repair | Free plan library quota set to **1** master resume for onboarding; applications remain **0** on free. Paid/test plans unchanged. Isolation/resume tests use `give_plan` where multi-resume needed. |
| Status | FIXED (code + focused tests green) |

## DEF-002 — `test_resumes_are_private` KeyError / failure

| | |
| --- | --- |
| Severity | P0 |
| Root cause | Cascade from DEF-001: Alice upload returned 403 `PLAN_LIMIT_REACHED`, response had no `data.id`, test crashed. **Not a confirmed IDOR.** Ownership handlers still return 404 for cross-user access once upload succeeds. |
| Repair | Quota fix + explicit `give_plan` in isolation test + free-plan boundary test. |
| Status | FIXED (isolation suite green in focused pack) |

## DEF-003 — Live external flags defaulted true

| | |
| --- | --- |
| Severity | P0 |
| Root cause | Four-partials work flipped discovery/integrations/Playwright/Naukri defaults to `True`. |
| Repair | Reverted to fail-closed defaults + production break-glass `ALLOW_LIVE_EXTERNAL_ACTIONS`. |
| Status | FIXED |

## DEF-007 — Settings / env.example expectations

| | |
| --- | --- |
| Severity | P1 |
| Root cause | Shell `APP_ENV=test` pollution broke Settings(_env_file=None) assertions; `.env.example` comments still said defaults true. |
| Repair | Tests `delenv("APP_ENV")`; `.env.example` comments updated to fail-closed. |
| Status | FIXED (focused settings tests green) |

## DEF-008 — Portal allowlist LinkedIn

| | |
| --- | --- |
| Severity | P1 |
| Root cause | `BLOCKED_HOSTS` emptied; LinkedIn allowed when live path opened. |
| Repair | Allowlist requires destination+Playwright flags (and production break-glass) for all live-apply hosts; LinkedIn blocked when flags off. |
| Status | FIXED (allowlist test green) |
