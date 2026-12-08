# Defect register — final engineering closure (2026-12-08)

| ID | Sev | Status | Notes |
| --- | --- | --- | --- |
| DEF-001 | P0 | CLOSED | Free resumes=1 |
| DEF-002 | P0 | CLOSED | Isolation cascade fixed |
| DEF-003 | P0 | CLOSED | Fail-closed defaults |
| DEF-004 | P0 | OPEN | Forms A–F unsigned — owner wet-ink only; packet ready (`OWNER_SIGN_OFF_PACKET.md`) |
| DEF-005 | P0 | CLOSED | Docker PG :5435 / Redis :6380; ops cert PASS |
| DEF-007 | P1 | CLOSED | Settings/env isolation |
| DEF-008 | P1 | CLOSED | Allowlist fail-closed |
| DEF-009 | P1 | CLOSED | Vitest 244/244 |
| DEF-010 | P1 | CLOSED | Automation/agent entitlements |
| DEF-011 | P1 | CLOSED | Mock interview entitlements |
| DEF-012 | P1 | CLOSED | Out of scope 1.2.27; landing marketing removed; not sold as available |
| DEF-013 | P2 | CLOSED | Release packaging + commit of Alembic 0053–0074 / remediation tree |
| DEF-014 | P2 | MITIGATED | Checkout/monetization fail-closed OFF; PSP checklist ready; Form F still required to enable |
| DEF-015 | P2 | DEFERRED | Hosted staging high-concurrency load not run; local baseline only |
| DEF-016 | P2 | CLOSED | Plan-catalogue test drift |
| DEF-017 | P2 | CLOSED | Playwright sync + browser apply host |
| DEF-018 | P3 | CLOSED | Misclassified Playwright strict-mode assertion; login form was interactive; closure 14/14 |

Production: **CONDITIONAL GO** pending owner Forms A–E (Form F = DEFER if monetization stays off).  
Full GO still blocked on Form signatures (+ Form F/PSP if selling). See `CONDITIONAL_GO_DECISION.md`.
