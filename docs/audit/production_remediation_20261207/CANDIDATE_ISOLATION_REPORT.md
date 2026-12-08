# R1 — Candidate isolation

## DEF-002 verdict

**Not a confirmed data breach.** Failure mode was upload rejection under free plan quota (`PLAN_LIMIT_REACHED`), which broke the isolation test before ownership asserts ran.

## Coverage exercised (focused pack)

| Resource | Cross-candidate result |
| --- | --- |
| Resumes list/download/patch/default/delete | Bob → Alice resume: **404** |
| Profile / search prefs / application prefs | Private |
| Applications / jobs / export / dashboard stats / usage | Scoped to owner |
| Notifications read / read-all | Private |
| CSRF token cross-user | **403** |
| Free plan second resume | **403 PLAN_LIMIT_REACHED** |

## Accounts

Isolated Alice/Bob via `make_user` + optional `give_plan` for multi-resume path.

## Remaining work

- Expand IDOR matrix to cover letters, AI conversations, mail vault, reports, admin vs candidate (R5).
- Admin permission separation not fully retested in this wave.

## Evidence

`evidence/r0_r1_junit.xml` — isolation + resume cases **passed**.
