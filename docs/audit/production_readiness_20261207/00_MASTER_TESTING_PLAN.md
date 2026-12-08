# ApplyX AI — Master Testing Plan (Production Readiness Audit)

**Audit ID:** `PR-20261207`  
**Workspace:** `D:\xampp\htdocs\applyxainew`  
**Started:** 2026-12-07  
**Product version file:** `VERSION` = **1.2.27**  
**Git:** branch `socialapp` @ `3763362` (ahead of `origin/socialapp` by 6; **large dirty working tree** — preserved, not reset)  
**Alembic code head:** **0074** (`20261207_0074_linkedin_naukri_destinations.py`)  
**Mode:** Evidence-based audit; no production deploy; no real job submissions/payments/emails in automated tests

---

## Decision policy

Final verdict uses: **GO** | **CONDITIONAL GO** | **NO-GO**.

Production remains **NO-GO** if any of: critical security issues, candidate data leakage, unauthorized live application submission, DB integrity failures, unresolved P0 defects, or mandatory runtime validation blockers (isolated PG/Redis/Docker).

---

## Phase map

| Phase | Focus | Isolation rule | Status in this audit |
|------:|-------|----------------|----------------------|
| 1 | Repository & architecture | Read-only | **EXECUTED** |
| 2 | Test environment validation | No shared prod Redis/PG | **EXECUTED** |
| 3 | Backend / API | `APP_ENV=test`, in-memory SQLite | **EXECUTED (partial suite + full suite in progress / recorded)** |
| 4 | Database / migrations | No prod DB; `TEST_POSTGRES_URL` required for PG | **EXECUTED with limitations** |
| 5 | Frontend / public site | Vitest local; Playwright e2e optional | **EXECUTED (Vitest)** |
| 6 | AI workforce | Mock providers only | **EXECUTED (inventory — NOT IMPLEMENTED)** |
| 7 | Company DB / discovery | No live scrape against ToS-blocked hosts in audit | **PARTIAL** |
| 8 | Candidate journey E2E | Sandbox / mock destinations | **PARTIAL / NOT fully browser-E2E** |
| 9 | Security & privacy | Local authorized tests only | **PARTIAL** |
| 10 | Performance | Staged concurrency only if isolation OK | **BLOCKED** (no isolated Redis/PG/Docker daemon) |
| 11 | Billing / integrations | Null/sandbox providers | **PARTIAL** |
| 12 | Regression & readiness decision | Aggregate evidence | **EXECUTED** |

---

## Deliverables index

| # | Document |
|---|----------|
| 1 | This master plan |
| 2 | [`01_FEATURE_INVENTORY.md`](./01_FEATURE_INVENTORY.md) |
| 3 | [`02_REQUIREMENTS_TRACEABILITY.md`](./02_REQUIREMENTS_TRACEABILITY.md) |
| 3b | [`02b_ENVIRONMENT_VALIDATION.md`](./02b_ENVIRONMENT_VALIDATION.md) |
| 4 | [`03_TEST_CASE_INVENTORY.md`](./03_TEST_CASE_INVENTORY.md) |
| 5 | [`04_BACKEND_TESTING_REPORT.md`](./04_BACKEND_TESTING_REPORT.md) |
| 6 | [`05_FRONTEND_TESTING_REPORT.md`](./05_FRONTEND_TESTING_REPORT.md) |
| 7 | [`06_API_TESTING_REPORT.md`](./06_API_TESTING_REPORT.md) |
| 8 | [`07_DATABASE_TESTING_REPORT.md`](./07_DATABASE_TESTING_REPORT.md) |
| 9 | [`08_AI_WORKFORCE_TESTING_REPORT.md`](./08_AI_WORKFORCE_TESTING_REPORT.md) |
| 10 | [`09_COMPANY_JOB_DISCOVERY_REPORT.md`](./09_COMPANY_JOB_DISCOVERY_REPORT.md) |
| 11 | [`10_SECURITY_AUDIT_REPORT.md`](./10_SECURITY_AUDIT_REPORT.md) |
| 12 | [`11_PERFORMANCE_TESTING_REPORT.md`](./11_PERFORMANCE_TESTING_REPORT.md) |
| 13 | [`12_E2E_TESTING_REPORT.md`](./12_E2E_TESTING_REPORT.md) |
| 14 | [`13_DEFECT_REGISTER.md`](./13_DEFECT_REGISTER.md) |
| 15 | [`14_TEST_COVERAGE_REPORT.md`](./14_TEST_COVERAGE_REPORT.md) |
| 16 | [`15_PRODUCTION_READINESS_REPORT.md`](./15_PRODUCTION_READINESS_REPORT.md) |
| 17 | [`_cmd_evidence_phase1_2.txt`](./_cmd_evidence_phase1_2.txt) + pytest/vitest logs |
| 18 | [`16_REMEDIATION_ROADMAP.md`](./16_REMEDIATION_ROADMAP.md) |

---

## Explicit non-claims

- Historical Phase 17.2 pass counts are **not** reused as this audit’s pass evidence.
- Marketing “AI Career Manager / 10 AI workers” is **not** treated as implemented without code evidence.
- Local `:8010` health check proves a process is up; it does **not** prove production readiness.
