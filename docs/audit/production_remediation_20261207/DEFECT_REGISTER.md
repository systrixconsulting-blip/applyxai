# Defect register — final engineering closure (2026-12-08)

| ID | Sev | Status | Notes |
| --- | --- | --- | --- |
| DEF-001 | P0 | CLOSED | Free resumes=1 |
| DEF-002 | P0 | CLOSED | Isolation cascade fixed |
| DEF-003 | P0 | CLOSED | Fail-closed defaults |
| DEF-004 | P0 | OPEN | Forms A–F unsigned — owner wet-ink only; packet reconciled |
| DEF-005 | P0 | CLOSED | Docker PG :5435 / Redis :6380; ops cert PASS |
| DEF-007 | P1 | CLOSED | Settings/env isolation |
| DEF-008 | P1 | CLOSED | Allowlist fail-closed |
| DEF-009 | P1 | CLOSED | Vitest / frontend certification |
| DEF-010 | P1 | CLOSED | Automation/agent entitlements |
| DEF-011 | P1 | CLOSED | Mock interview entitlements |
| DEF-012 | P1 | CLOSED | Out of scope 1.2.27; landing marketing removed |
| DEF-013 | P2 | CLOSED | Alembic 0053–0074 + release tree committed |
| DEF-014 | P2 | MITIGATED | Monetization fail-closed OFF; null provider only while flags off; Form F still required to enable |
| DEF-015 | P2 | DEFERRED | Hosted staging high-concurrency load not run |
| DEF-016 | P2 | CLOSED | Plan-catalogue test drift |
| DEF-017 | P2 | CLOSED | Playwright sync + browser apply host |
| DEF-018 | P3 | CLOSED | Login bootstrap was test strict-mode misclassification; browser pack 14/14 (`evidence/r2_browser_def018_closure.txt`) |
| DEF-019 | P1 | CLOSED | Payment enablement no longer requires `ALLOW_LIVE_EXTERNAL_ACTIONS`; containment regression added |

Production: **CONDITIONAL GO** (engineering) / **UNAUTHORIZED** (deploy) pending owner Forms + staging acceptance.  
See `docs/governance/FINAL_RELEASE_SAFETY_VALIDATION.md`.
