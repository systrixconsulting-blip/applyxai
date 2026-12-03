# Phase 17.1 — Source-Control & Documentation Deletion Reconciliation (M17.1-F)

**Date:** 2026-12-03  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Branch:** `socialapp` @ `d2f6d08`  
**Final Inventory (`git status --short` / `-uall`):** `322` collapsed entries / `394` expanded paths (`71 M`, `47 D`, `276 ??`)  
**Policy observed:** Zero commits made; zero pushes; zero deletions committed or restored; zero artifacts deleted or moved.

---

## 1. Working-Tree Summary & Complete Path Accounting

Every single expanded path (`394`) maps cleanly (`1:1`, `0` unclassified, `0` duplicated) across three dispositions:

| Disposition Bucket | Count | Status Codes | Action Status |
|---|---:|---|---|
| **Active Commit Slices (1–11)** | **309** | `55 M` + `254 ??` | Proposed for phased owner-approved commits (`docs/planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md`) |
| **CRLF / Stat-Only No-Op Tracked Files** | **16** | `16 M` (`0` diff lines vs `HEAD`) | Do not bundle in feature diffs; refresh Git index / normalize EOL under owner sign-off |
| **Pending Documentation Deletions (Hold)** | **47** | `47 D` | **HOLD** — requires explicit owner review before committing or restoring (§3 below) |
| **Scratch / Generated Untracked Artifacts (Hold)** | **22** | `22 ??` | **HOLD** — do not commit; clean or ignore only after owner approval (§4 below) |
| **Total Reconciled Working Tree** | **394** | **`71 M + 47 D + 276 ??`** | Matches `git status --porcelain=v1 -uall` (`394`) and `git status --short` (`322`) |

---

## 2. Dependency Reconciliation Against `docs/COMMIT_SLICES.md`

### 2.1 Why `docs/COMMIT_SLICES.md` (2026-11-07) Needs Re-Ordering

`docs/COMMIT_SLICES.md` defined Slices **A–D** when only `105` paths (Documentation + Monetization Phase 1) were dirty. Since 2026-11-07, Phases 6–17.1 added Multi-Tenant Edge, Browser Isolation, Job Discovery, Application Preparations, Unified Execution + Playwright Runtime, Destination Integrations, Staging Docker/Nginx Hardening, Desktop Worker/Upload Scripts, and M17.1 Reliability fixes.

Crucially, **11 shared hub files** (classified in Slice 9 below) now contain cross-feature wiring across Slices 2–8:

1. `backend/app/main.py` — mounts routers for `catalogue`, `staff`, `admin_domains`, `institute`, `browser_executions`, `admin_job_sources`, `application_preparations`, and `application_executions`, plus `HostnameMiddleware`.
2. `backend/app/models/__init__.py` — imports ORM models across `monetization`, `domain`, `browser`, `discovery`, `application_preparation`, and `application_execution`.
3. `backend/app/models/enums.py` — defines enums shared across monetization, tenancy, discovery, preparations, executions, and alerts.
4. `backend/app/core/config.py` — declares default-`false` feature flags and staging safety checks for Slices 2–9.
5. `backend/app/worker.py` — registers Celery tasks and beat entries across outreach, mock interview feedback, discovery, and executions.
6. `backend/alembic/versions/20261107_0041...` through `20261203_0052...` — single linear Alembic chain (`0041` -> `0042` -> ... -> `0052`).
7. `frontend/src/App.tsx`, `frontend/src/layouts/AppShell.tsx`, `frontend/src/services/endpoints.ts`, `frontend/src/types.ts` — route tables, nav links, API clients, and shared TS interfaces spanning Slices 2, 3, 6, 7, and 9.
8. `backend/app/services/domain_service.py` & `backend/tests/test_admin_domains.py` — untracked (`??`) multi-tenant files modified during M17.1 for deterministic challenge tiebreaking (listed in Slice 11 or Slice 3; assigned cleanly once to Slice 11 with cross-reference to Slice 3).

### 2.2 Dependency-Safe Commit Ordering Rule

- **Slices 1 (`docs/`) and 10 (Desktop packaging + root engine) are standalone** and can be committed first with zero backend/frontend hub breakage.
- **Slices 2 through 8 are bottom-up feature modules** (models, migrations, schemas, services, routers, feature pages, and isolated tests). Committing `Slice 9` (`main.py`, `models/__init__.py`, `App.tsx`) **before** `Slices 2–8` would immediately break Python imports and TypeScript compilation.
- Therefore, **if committed in whole-file slices (no fragile `git add -p` splitting of hub files)**, the safe commit order is:
  - **Wave A (Safe standalone):** `Slice 1` (Docs/Governance) -> `Slice 10` (Desktop Packaging & Root Engine)
  - **Wave B (Bottom-up feature layers, or grouped `Wave B` atomic stack):** `Slice 2` -> `Slice 3` -> `Slice 4` -> `Slice 5` -> `Slice 6` -> `Slice 7` -> `Slice 8`
  - **Wave C (Wiring hubs, staging infra & M17.1 reliability):** `Slice 9` -> `Slice 11` (note: full `pytest` & `tsc` pass cleanly once Wave C joins Wave B; if per-commit `pytest` greenness is required at every single commit step, either squash Slices `2–9 + 11` into feature-by-feature hunk-staged commits or tag Wave B commits `[wip-stack]` up to Wave C).

### 2.3 CRLF / Stat-Only No-Op Tracked Files (`16` files, `0` diff lines)

Verified via `git diff --numstat` (`empty`) and `git diff --ignore-cr-at-eol --stat`:
`automation/sources/challenges.py`, `backend/app/models/candidate_referral.py`, `backend/app/services/career_ai_service.py`, `backend/app/services/professional_ai_service.py`, `backend/app/services/profile_ai_enhance_service.py`, `backend/tests/test_common_answers_ai_service.py`, `backend/tests/test_profile_ai_enhance_service.py`, `desktop/src/apiBackendStore.ts`, `desktop/src/autoUpdate.ts`, `frontend/e2e/smoke.spec.ts`, `frontend/src/components/DesktopServerStatus.tsx`, `frontend/src/lib/customQuestionsDedupe.ts`, `scripts/fetch_chromedriver.ps1`, `tests/test_challenges.py`, `tests/test_manual_login_retry.py`, `tests/test_naukri_apply_loop.py`.

**Recommendation:** Refresh index / normalize EOL (`git add --renormalize` or index refresh) under owner supervision **separately** so desktop/AI/engine diffs are not cluttered by zero-change entries.

---

## 3. Complete Review of All 47 Deleted Documentation Files

Each of the `47 D` files was inspected directly in `HEAD` (`d2f6d08`) and scanned across all active `.md`, `.py`, `.ts`, `.tsx`, `.ps1`, and `.sh` files.

### Summary of Dispositions

- **RESTORE / RECREATE (`13` files):** Contain unique legal/licensing history (`contributors.md`, `legal.md`), active script/UI references (`DEVELOPMENT.md`, `BILLING.md`, `PRODUCTION_OPS.md`), unique test-fixture/desktop/release runbooks (`desktop/README.md`, `tests/fixtures/linkedin_profile/README.md`, `RELEASE_VERSION.md`, `EMAIL.md`, `PARTNER_PAYOUT.md`, `README.md`), or feature specs referenced in ops.
- **HOLD / FIX BROKEN LINKS FIRST (`5` files):** `docs/AUDIT.md` (`26` refs), `docs/ARCHITECTURE_AUDIT.md` (`5` refs), `docs/SECURITY_AUDIT.md` (`2` refs), `docs/SECURITY.md` (`1` ref), `docs/AUTOMATION.md` (`1` ref) are actively linked by remaining Phase 10–16 audit docs (`docs/PHASE12–16*.md` and `docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md`).
- **SAFE TO COMMIT DELETION OR ARCHIVE (`29` files):** Superseded pre-Phase-10 audits, obsolete community-era configuration guides (`config-*.md`), or redundant checklists fully replaced by `docs/audit/deep_enterprise_audit/*`, `docs/PHASE15_*`, `docs/PHASE16_*`, and `docs/MASTER_PROJECT_PLAN.md` (recommend quick owner sign-off; optionally tag/archive pre-deletion).

### Full 47-File Table

| # | Deleted Path | Lines in `HEAD` | Original Purpose | Migrated? | Replacement Path | Unique Info Lost if Deleted? | Active Refs Found | Recommended Disposition |
|---:|---|---:|---|---|---|---|---:|---|
| 1 | `README.md` | 1 | Root repository landing file (already blank 1-line file in `d2f6d08`) | No | `docs/README.md` (index only) | Root landing page missing | 13 (`docs/*` mentions) | **RESTORE & POPULATE** (root entry README) |
| 2 | `CONTRIBUTING.md` | 168 | AGPL-era community contributor guide (`community-version` branch rules) | N/A (stale) | `docs/WAVE0_GOVERNANCE_HANDOFF.md` | Historical `community-version` workflow only | 2 (Phase 17 audits) | **COMMIT DELETION** (or rewrite for MIT workflow) |
| 3 | `desktop/README.md` | 48 | Electron desktop dev stack quickstart (`5173`/`8010`/worker) | Partial | `docs/audit/deep_enterprise_audit/06_DESKTOP_AGENT_AUDIT.md` | **Yes** — exact 3-terminal dev launch guide | 1 (Phase 17.0) | **RESTORE** |
| 4 | `tests/fixtures/linkedin_profile/README.md` | 15 | Guide for capturing HTML fixtures for LinkedIn profile sync tests | **No** | None | **Yes** — exact fixture capture & dry-run instructions | 1 (Phase 17.0) | **RESTORE** |
| 5 | `docs/contributor-consent/contributors.md` | 36 | Aug 2026 AGPL-3.0 -> MIT relicense provenance & contributor acknowledgements | **No** | None (`NOTICE` referenced) | **YES (CRITICAL LEGAL RECORD)** | 0 | **RESTORE (DO NOT DELETE)** |
| 6 | `docs/legal.md` | 53 | Disclaimer, LinkedIn Terms notice, liability & no-warranty terms | **No** | None | **YES (LEGAL DISCLAIMER)** | 0 | **RESTORE (DO NOT DELETE)** |
| 7 | `docs/RELEASE_VERSION.md` | 17 | `VERSION` + `scripts/build_desktop.ps1` release artifact mapping | Partial | `docs/audit/PHASE16_4_Z2_RELEASE_ARTIFACT_CLEANUP.md` | **Yes** — concise version-bump procedure | 0 | **RESTORE** (or fold into `desktop/README.md`) |
| 8 | `docs/DEVELOPMENT.md` | 180 | Local backend/frontend/DB setup & Razorpay test workflow | Partial | `docs/SITE_AUDIT_COMPARE.md` / `PHASE15_ENVIRONMENT_CONFIGURATION.md` | **Yes** — local dev reference **linked in frontend UI** | 2 (`frontend/src/*`) | **RESTORE** (or update `frontend/src/services/api.ts` & `LinkedInCapturedQuestions.tsx`) |
| 9 | `docs/BILLING.md` | 24 | Razorpay production requirement + Stripe toggle + `sync-plans` CLI | Partial | `docs/monetization/PHASE_2_GATE_CLOSURE_REVIEW.md` | **Yes** — concise payment env contract **linked in script** | 1 (`scripts/verify_production_ops.sh`) | **RESTORE** (or update `verify_production_ops.sh`) |
| 10 | `docs/PRODUCTION_OPS.md` | 98 | EC2 production ops runbook | Yes (superseded) | `docs/PHASE15_DEPLOYMENT_RUNBOOK.md` | Minimal; **still linked by script** | 1 (`scripts/update_server.sh`) | **RESTORE OR RETARGET SCRIPT** (`update_server.sh:60`) |
| 11 | `docs/EMAIL.md` | 30 | Hostinger SMTP (`smtp.hostinger.com:465`, `noreply@applyxai.com`, SPF/DKIM, DB priority) | Partial | `docs/PHASE15_ENVIRONMENT_CONFIGURATION.md` | **Yes** — Hostinger-specific `553 5.7.1` troubleshooting | 0 | **RESTORE** (or append to `PHASE15_ENVIRONMENT_CONFIGURATION.md`) |
| 12 | `docs/PARTNER_PAYOUT.md` | 23 | Partner KYC gate + RazorpayX `RAZORPAYX_ACCOUNT_NUMBER` payout workflow | Partial | `docs/audit/deep_enterprise_audit/05_MONETIZATION_AND_PAYMENT_AUDIT.md` | **Yes** — admin step-by-step manual vs `Pay now` rules | 0 | **RESTORE** |
| 13 | `docs/AUDIT.md` | 257 | Legacy master technical audit | Yes | `docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md` | Historical baseline | **26** (`docs/PHASE10–14*`) | **HOLD / RETARGET LINKS FIRST** |
| 14 | `docs/ARCHITECTURE_AUDIT.md` | 300 | Legacy architecture audit | Yes | `docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md` | Historical baseline | **5** (`docs/PHASE12–14*`, deep audit) | **HOLD / RETARGET LINKS FIRST** |
| 15 | `docs/SECURITY_AUDIT.md` | 44 | Legacy security audit supplement | Yes | `docs/audit/deep_enterprise_audit/11_SECURITY_AUDIT.md`, `PHASE15_SECURITY_REVIEW.md` | Superseded | **2** (`PHASE16_3`, deep audit) | **HOLD / RETARGET LINKS FIRST** |
| 16 | `docs/SECURITY.md` | 93 | Legacy security overview | Yes | `docs/audit/deep_enterprise_audit/11_SECURITY_AUDIT.md`, `PHASE15_SECURITY_REVIEW.md` | Superseded | **1** (`PHASE15_ENTERPRISE*`) | **HOLD / RETARGET LINK FIRST** |
| 17 | `docs/AUTOMATION.md` | 152 | Automation engine integration overview | Partial | `docs/audit/deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md` | Agent worker flow summary | **1** (deep audit `00_MASTER*`) | **HOLD / RETARGET LINK OR RESTORE** |
| 18 | `docs/MOCK_INTERVIEW.md` | 47 | Candidate mock interview feature docs | Partial | `docs/audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md` | Feature spec details | 0 | **REVIEW (Restore or consolidate into feature docs)** |
| 19 | `docs/MOCK_INTERVIEW_BEHAVIOR.md` | 19 | On-camera behavioral analysis spec | Partial | `docs/audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md` | Camera/behavior criteria | 0 | **REVIEW (Restore or merge)** |
| 20 | `docs/MOCK_INTERVIEW_IMPLEMENTATION_PLAN.md` | 37 | Mock interview implementation status | Yes | `docs/MASTER_PROJECT_PLAN.md` | Historical plan only | 0 | **COMMIT DELETION** (superseded) |
| 21 | `docs/INSTITUTE_OUTREACH.md` | 74 | Admin institute outreach feature guide | Partial | `docs/audit/deep_enterprise_audit/03_ADMIN_AND_AGENT_WORKFLOWS.md` | Operator guide details | 0 | **REVIEW (Restore or merge)** |
| 22 | `docs/OUTREACH_SCRAPE_OVERHAUL.md` | 75 | Verified discovery outreach scrape pipeline spec | Partial | `docs/PHASE9_JOB_DISCOVERY_SOURCE_INTEGRATION_AUDIT.md` | Scrape pipeline design notes | 0 | **REVIEW (Archive or commit deletion)** |
| 23 | `docs/AGENT_WINDOWS.md` | 320 | Windows agent build/packaging notes | Partial | `docs/audit/deep_enterprise_audit/06_DESKTOP_AGENT_AUDIT.md` | Detailed PyInstaller/Windows troubleshooting | 0 | **REVIEW (Archive or commit deletion)** |
| 24 | `docs/INSTALLER.md` | 263 | Inno Setup / desktop installer packaging notes | Partial | `docs/audit/deep_enterprise_audit/06_DESKTOP_AGENT_AUDIT.md` | Inno/NSIS build steps | 0 | **REVIEW (Archive or commit deletion)** |
| 25 | `docs/WINDOWS_SETUP.md` | 90 | Legacy `C:\xampp\htdocs\applyxainew` Windows setup | Yes | `docs/SITE_AUDIT_COMPARE.md` / `PHASE15_*` | Superseded (still references `C:\`) | 0 | **COMMIT DELETION** |
| 26 | `docs/API.md` | 309 | Legacy API overview | Yes | FastAPI OpenAPI + `deep_enterprise_audit/*` | Point-in-time snapshot | 0 | **COMMIT DELETION** |
| 27 | `docs/API_INVENTORY.md` | 69 | Legacy endpoint inventory | Yes | `deep_enterprise_audit/*` | Point-in-time snapshot | 0 | **COMMIT DELETION** |
| 28 | `docs/AUDIT_FINDINGS.md` | 40 | Legacy findings register | Yes | `deep_enterprise_audit/15_PRODUCTION_GAPS.md` | Superseded | 0 | **COMMIT DELETION** |
| 29 | `docs/AUTOMATION_AUDIT.md` | 65 | Legacy automation audit | Yes | `deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md` | Superseded | 0 | **COMMIT DELETION** |
| 30 | `docs/DATABASE.md` | 91 | Legacy DB schema summary | Yes | `deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md` | Superseded (`0041` era) | 0 | **COMMIT DELETION** |
| 31 | `docs/DATABASE_AUDIT.md` | 53 | Legacy DB audit | Yes | `deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md` | Superseded | 0 | **COMMIT DELETION** |
| 32 | `docs/P0_LAUNCH_CHECKLIST.md` | 40 | Legacy P0 checklist | Yes | `docs/PHASE15_1_PRODUCTION_READINESS_CLOSURE_AUDIT.md` | Superseded | 0 | **COMMIT DELETION** |
| 33 | `docs/PENDING_PARTIAL_WORK.md` | 96 | Legacy pending work list | Yes | `docs/MASTER_PLAN_TRACEABILITY.md`, `docs/BACKLOG.md` | Superseded | 0 | **COMMIT DELETION** |
| 34 | `docs/PRODUCTION_READINESS.md` | 55 | Legacy production readiness note | Yes | `docs/PHASE16_FINAL_INFRASTRUCTURE_READINESS_AUDIT.md` | Superseded | 0 | **COMMIT DELETION** |
| 35 | `docs/SAAS_ROADMAP.md` | 285 | Pre-Master-Plan SaaS roadmap | Yes | `docs/MASTER_PROJECT_PLAN.md` | Superseded | 0 | **COMMIT DELETION** |
| 36 | `docs/SECURITY_CHECKLIST.md` | 227 | Legacy agent security checklist | Yes | `docs/PHASE15_SECURITY_REVIEW.md`, `11_SECURITY_AUDIT.md` | Superseded | 0 | **COMMIT DELETION** |
| 37 | `docs/SECURITY_SIGNOFF_TEMPLATE.md` | 17 | Legacy sign-off stub | Yes | `docs/monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md` | Superseded | 0 | **COMMIT DELETION** |
| 38 | `docs/SITE_AUDIT.md` | 31 | Legacy operations checklist | Yes | `docs/SITE_AUDIT_COMPARE.md` | Superseded | 0 | **COMMIT DELETION** |
| 39 | `docs/TESTING_REPORT.md` | 120 | Point-in-time test report | Yes | `deep_enterprise_audit/14_END_TO_END_TEST_RESULTS.md`, `PHASE17_1_*` | Point-in-time snapshot | 0 | **COMMIT DELETION** |
| 40 | `docs/config-personals.md` | 42 | Legacy CLI bot `config/personals.py` reference | Partial | Comments in `config/personals.py` | User-facing reference for tracked `config/*.py` | 0 | **REVIEW (Archive or delete if CLI bot docs retired)** |
| 41 | `docs/config-questions.md` | 89 | Legacy CLI bot `config/questions.py` reference | Partial | Comments in `config/questions.py` | User-facing reference | 0 | **REVIEW (Archive or delete)** |
| 42 | `docs/config-search.md` | 94 | Legacy CLI bot `config/search.py` reference | Partial | Comments in `config/search.py` | User-facing reference | 0 | **REVIEW (Archive or delete)** |
| 43 | `docs/config-secrets.md` | 44 | Legacy CLI bot `config/secrets.py` reference | Partial | Comments in `config/secrets.py` | User-facing reference | 0 | **REVIEW (Archive or delete)** |
| 44 | `docs/config-settings.md` | 73 | Legacy CLI bot `config/settings.py` reference | Partial | Comments in `config/settings.py` | User-facing reference | 0 | **REVIEW (Archive or delete)** |
| 45 | `docs/configuration.md` | 55 | Legacy CLI bot config overview | Partial | `config/_overrides.py` | CLI bot config overview | 0 | **REVIEW (Archive or delete)** |
| 46 | `docs/install.md` | 61 | Legacy CLI bot installation guide | Yes | Desktop / SaaS setup | Superseded | 0 | **COMMIT DELETION** |
| 47 | `docs/support.md` | 40 | Legacy community socials/support links | Yes | `support@applyxai.com` in app | Community links superseded | 0 | **COMMIT DELETION** |

---

## 4. Generated & Scratch Artifact Inspection + `.gitignore` Recommendations

| Artifact Path | Count | Observed Timestamp & Size | Purpose / Status | Disposition |
|---|---:|---|---|---|
| `.tmp-asar-extract/` | `18` non-ignored (`node_modules/` ignored) | `2026-12-03`, ~3.5 MB | Temporary ASAR extraction of `applyxai-desktop` `v1.2.2` for inspection | **DISPOSABLE** — delete after owner approval; never commit |
| `celerybeat-schedule.bak`, `.dat`, `.dir` | `3` | `2026-10-19`, `95` / `4,120` / `95` B | Local `shelve` state from an earlier local `celery -B` test run | **DISPOSABLE** — stale (`2026-10-19`); remove on approval or configure `--schedule=storage/celerybeat-schedule` |
| `frontend/test-results/.last-run.json` | `1` | `2026-10-30`, `45` B (`{"status":"passed","failedTests":[]}`) | Playwright E2E runner metadata output | **DISPOSABLE** — test output artifact; never commit |

### Precise `.gitignore` Rules Recommended (Apply Only After Owner Approval)

Append under a `# Local runtime & scratch artifacts` section in `.gitignore`:

```gitignore
# Local scratch / Celery Beat / Playwright E2E outputs
.tmp-asar-extract/
celerybeat-schedule*
frontend/test-results/
playwright-report/
```

---

## 5. Complete Reconciled File Inventory by Slice (Summary)

Full per-slice file lists and exact staging commands are documented in `docs/planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md`:

- **Slice 1 — Documentation & governance:** `143` files (`2 M` + `141 ??` inside `docs/`, excluding the 4 Phase 17.1 deliverables placed in Slice 11)
- **Slice 2 — Monetization Phase 1:** `23` files (`4 M` + `19 ??`)
- **Slice 3 — Multi-tenant architecture:** `28` files (`4 M` + `24 ??`) — note `domain_service.py` & `test_admin_domains.py` are tracked in Slice 11 due to M17.1 tiebreaker changes
- **Slice 4 — Browser execution foundation:** `6` files (`6 ??`)
- **Slice 5 — Job discovery and hardening:** `11` files (`2 M` + `9 ??`)
- **Slice 6 — Candidate application preparation:** `8` files (`1 M` + `7 ??`)
- **Slice 7 — Unified execution engine:** `13` files (`13 ??`)
- **Slice 8 — Destination integrations:** `4` files (`4 ??`)
- **Slice 9 — Staging infrastructure, shared app/DB/worker hubs & operational hardening:** `53` files (`31 M` + `22 ??`)
- **Slice 10 — Desktop packaging, upload scripts & root engine:** `9` files (`5 M` + `4 ??`)
- **Slice 11 — M17.1 test reliability remediation & audit deliverables:** `11` files (`1 M` + `10 ??`)
- **Hygiene Group (`0` diff lines):** `16` files (`16 M`)
- **Hold — Deleted docs:** `47` files (`47 D`)
- **Hold — Scratch artifacts:** `22` files (`22 ??`)
- **Total:** `143 + 23 + 28 + 6 + 11 + 8 + 13 + 4 + 53 + 9 + 11 + 16 + 47 + 22 = 394` paths.
