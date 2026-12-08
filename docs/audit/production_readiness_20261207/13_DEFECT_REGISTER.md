# Defect register — PR-20261207

Severity: **P0** Critical · **P1** High · **P2** Medium · **P3** Low

| ID | Sev | Area | Summary | Evidence | Status |
|----|-----|------|---------|----------|--------|
| DEF-001 | P0 | Resumes / plans | Resume uploads return `PLAN_LIMIT_REACHED` with **0**/month in tests | `_pytest_backend_core.txt`, junit | OPEN |
| DEF-002 | P0 | Isolation | `test_resumes_are_private` KeyError `data` | same | OPEN |
| DEF-003 | P0 | Config / security | Live discovery + destination + Playwright defaults **True** | settings snapshot | OPEN |
| DEF-004 | P0 | Governance | Forms A–F unsigned; Wave 3 checkout enable blocked | BACKLOG | OPEN |
| DEF-005 | P0 | Infra | Docker daemon down; no isolated PG/Redis; W0-05 blocked | Phase 2 → remediation 2026-12-07: compose healthy on :5435/:6380; W0-05 matrix green | **CLOSED** |
| DEF-006 | P1 | Discovery | `test_matching_authorization_and_catalogue` fails | pytest | OPEN |
| DEF-007 | P1 | Settings | `test_development_defaults_need_no_environment` / env.example tests fail after flag default changes | pytest full | OPEN |
| DEF-008 | P1 | Portal allowlist | `test_allowlist_blocks_private_and_linkedin` fails (LI unblock) | pytest full | OPEN |
| DEF-009 | P1 | Frontend | 8 Vitest failures (HomeDashboard, LiveInterview, Admin×3, Institute×2) | `_vitest.txt` | OPEN |
| DEF-010 | P1 | Automation/agent | Multiple automation_api + agent_e2e failures/errors in full suite | junit | OPEN |
| DEF-011 | P1 | Mock/live interview | Multiple mock_interview + live_interview test failures | junit | OPEN |
| DEF-012 | P1 | Product | AI workforce (10 agents) marketed but **not implemented** | code search | OPEN |
| DEF-013 | P2 | Source control | Huge dirty tree; migrations 0053–0074 untracked | `git status` | OPEN |
| DEF-014 | P2 | Billing | Null payment provider; checkout v2 flag off | config | OPEN (expected until Form F) |
| DEF-015 | P2 | Performance | Load tests not runnable | Phase 10 | OPEN |
| DEF-016 | P3 | Docs drift | BACKLOG vs four-partials closure on ATS/ledger | docs | OPEN |

**Full suite totals (junit):** 1058 tests · **979 passed** · **54 failed** · **23 errors** · 2 skipped · ~676s
