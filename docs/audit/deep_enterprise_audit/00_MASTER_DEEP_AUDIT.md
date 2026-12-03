# ApplyX AI — Deep Enterprise Audit (Master)

**Audit date:** 2026-12-01  
**Mode:** Read-only (no application, database, or production configuration changes)  
**Repository:** `c:\xampp\htdocs\applyxainew`  
**Branch / commit (local):** `socialapp` @ `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` (dirty tree)  
**Production host checked:** `https://applyxai.com` (HTTP + SSH read-only ops verify)

**Related (out of scope for this pack’s depth):** [`docs/SITE_AUDIT_COMPARE.md`](../../SITE_AUDIT_COMPARE.md) — public marketing/API smoke only.

---

## Historical audit artefacts

| Artefact | Status |
|----------|--------|
| `docs/APPLYX_AI_COMPLETE_AUDIT.md` | **Not found** in working tree or `git log --all` name search |
| `docs/AUDIT.md` | Archived under [`docs/archive/AUDIT.md`](../../archive/AUDIT.md) (preserved from `d2f6d08`) |
| `docs/ARCHITECTURE_AUDIT.md` | Archived under [`docs/archive/ARCHITECTURE_AUDIT.md`](../../archive/ARCHITECTURE_AUDIT.md) (preserved from `d2f6d08`) |
| `docs/monetization/*` | **16 files** on disk; gate/closeout evidence for Phase 1–2 |
| `docs/SITE_AUDIT_COMPARE.md` | **2026-12-01** local vs production public surface |

---

## Executive findings (top severity)

| ID | Severity | Finding | Evidence |
|----|----------|---------|----------|
| AUDIT-DEEP-001 | **CRITICAL** | Production `APP_ENV=development` | SSH `grep ^APP_ENV= /home/ubuntu/applyxai/.env` → `APP_ENV=development`; `/api/health` returns `env: development` |
| AUDIT-DEEP-002 | **CRITICAL** | Production `PAYMENT_PROVIDER=null` | SSH `.env`: `PAYMENT_PROVIDER=null`; grants plans without real payment when checkout path uses null provider (`backend/app/services/payments/null.py`) |
| AUDIT-DEEP-003 | **HIGH** | OpenAPI exposed on production | `GET https://applyxai.com/api/docs` and `/api/openapi.json` → **200** (disabled only when `APP_ENV=production` in `backend/app/main.py`) |
| AUDIT-DEEP-004 | **HIGH** | DB migration lag on production | SSH `alembic current` → **0040**; repo head **`20261107_0041_monetization_catalogue_staff.py`**; local `0041 (head)` |
| AUDIT-DEEP-005 | **HIGH** | Monetization Phase 2 **NO-GO**; Phase 1 formal acceptance **pending** | `docs/monetization/PHASE_2_GATE_CLOSURE_REVIEW.md` |
| AUDIT-DEEP-006 | **HIGH** | No Android application in repository | Zero `*.kt` / `android/` tree |
| AUDIT-DEEP-007 | **MEDIUM** | Resume malware scan disabled in prod | `verify_production_ops.sh`: ClamAV not configured |
| AUDIT-DEEP-008 | **MEDIUM** | Backup script only; no scheduled backup evidence | `scripts/backup_postgres.sh`; SSH `crontab -l` empty for ubuntu |
| AUDIT-DEEP-009 | **MEDIUM** | Celery beat signal weak for mock interview abandon | Ops verify WARN: no `abandon_stale_mock_interviews` log in 25h |
| AUDIT-DEEP-010 | **LOW** | Standalone `agent/VERSION.txt` (1.1.8) vs product `VERSION` (1.2.22) | Paths: `agent/VERSION.txt`, `VERSION` |

---

## What is working (evidence-based)

| Area | Verdict | Evidence |
|------|---------|----------|
| Public HTTPS + security headers | **PASS** | HSTS, CSP, `X-Frame-Options` on `https://applyxai.com` |
| systemd + Redis rate limit | **PASS** | SSH ops verify: `applyxai-backend` / `applyxai-celery` active; `RATE_LIMIT_STORAGE_URL=redis://...` |
| Core RBAC / tenant isolation (automated) | **PASS** | `168 passed` pytest bundle (`APP_ENV=test`) incl. `test_isolation.py`, `test_auth_api.py`, `test_monetization_phase1.py` |
| Frontend unit tests | **PASS** | Vitest **152 passed** (2026-12-01) |
| Desktop agent release API | **PASS** | `/api/site/agent-release` version **1.2.22** local and prod |
| Naukri/LinkedIn automation unit tests (repo root) | **Not run** — collection error without engine path; logic covered in `automation/` + `backend/tests/test_automation_api.py` |

---

## Test execution summary (this audit)

| Suite | Environment | Command | Result |
|-------|-------------|---------|--------|
| Backend enterprise bundle | Local, `APP_ENV=test` | `pytest` 10 modules (auth, isolation, monetization, billing, agent, security, institute, admin, automation, plans) | **168 passed** |
| Backend full `backend/tests` | Local, default env | `pytest backend/tests` | **Unreliable** — many collection/setup errors without `APP_ENV=test` (do not use as regression signal) |
| Vitest | Local `frontend/` | `npm test -- --run` | **152 passed** |
| Playwright e2e | Not run | Requires `E2E_EMAIL` / `E2E_PASSWORD` | **Skipped** (no credentials in audit environment) |
| Production ops | EC2 SSH read-only | `scripts/verify_ec2_ops.ps1` | **OK** (with WARNs noted in `01_PRODUCTION_OPERATIONS.md`) |

---

## Report index

| # | Document |
|---|----------|
| 01 | [Production operations](./01_PRODUCTION_OPERATIONS.md) |
| 02 | [Authentication & RBAC](./02_AUTHENTICATION_AND_RBAC.md) |
| 03 | [Admin & internal agent](./03_ADMIN_AND_AGENT_WORKFLOWS.md) |
| 04 | [Candidate & institute](./04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md) |
| 05 | [Monetization & payments](./05_MONETIZATION_AND_PAYMENT_AUDIT.md) |
| 06 | [Desktop agent](./06_DESKTOP_AGENT_AUDIT.md) |
| 07 | [Naukri / LinkedIn automation](./07_NAUKRI_LINKEDIN_AUTOMATION.md) |
| 08 | [Job discovery](./08_JOB_DISCOVERY_AUDIT.md) |
| 09 | [AI providers](./09_AI_PROVIDER_AUDIT.md) |
| 10 | [Android](./10_ANDROID_AUDIT.md) |
| 11 | [Security](./11_SECURITY_AUDIT.md) |
| 12 | [Database & integrity](./12_DATABASE_AND_INTEGRITY.md) |
| 13 | [Performance & scalability](./13_PERFORMANCE_AND_SCALABILITY.md) |
| 14 | [E2E test results](./14_END_TO_END_TEST_RESULTS.md) |
| 15 | [Production gaps](./15_PRODUCTION_GAPS.md) |
| 16 | [Implementation roadmap](./16_FINAL_IMPLEMENTATION_ROADMAP.md) |

---

## Enterprise readiness decision

**Verdict: NO-GO** for enterprise / general-availability production readiness.

**Rationale (evidence-based):**

1. Production is configured as **development** (`APP_ENV=development`), which defeats production hardening (OpenAPI exposure, cookie secure defaults, startup validators).
2. **Real payments are not enforced** on the live server (`PAYMENT_PROVIDER=null`).
3. **Schema drift**: production DB at migration **0040**, codebase at **0041** (monetization staff/catalogue).
4. **Governance**: Phase 2 checkout **NO-GO**; Phase 1 lacks formal human acceptance (`PHASE_2_GATE_CLOSURE_REVIEW.md`).
5. **Android** mobile surface **missing** from the repo.
6. **Operational resilience**: backup automation and restore evidence **not demonstrated**.

**CONDITIONAL GO** applies only to **controlled beta** of the existing SaaS web + desktop automation **after** remediating AUDIT-DEEP-001 through AUDIT-DEEP-004 and recording risk acceptance for remaining MEDIUM items — not for “production-ready” enterprise sign-off.

---

## Auditor constraints observed

- No production service restarts, no `.env` edits, no migrations on EC2.
- No real job applications or third-party account interactions.
- No code changes in `backend/`, `frontend/`, `desktop/`, `agent/`, or `automation/`.