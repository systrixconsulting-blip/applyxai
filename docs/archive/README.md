# Documentation Archive & Deletion Reconciliation Index

**Reconciled:** 2026-12-03 (Phase 17.1-S1 Option B1)  
**Historical Source Commit:** `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` (`d2f6d08`)

This directory preserves **15** historical or partially superseded documents restored from `d2f6d08` (secret-scanned with zero credentials or personal data) and documents the **20** superseded documentation deletions accepted under Option B1.

---

## 1. Preserved Historical Audit & Architecture Documents (5 Files)

| Original Path | Archive Path | Replacement Documentation | Reason for Archival | Historical Commit | Current Applicability |
|---|---|---|---|---|---|
| `docs/AUDIT.md` | [`docs/archive/AUDIT.md`](./AUDIT.md) | [`docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md`](../audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md) | Historical end-to-end audit superseded by 2026-12-01 deep audit; preserved for reference continuity | `d2f6d08` | **Historical reference only** |
| `docs/ARCHITECTURE_AUDIT.md` | [`docs/archive/ARCHITECTURE_AUDIT.md`](./ARCHITECTURE_AUDIT.md) | [`docs/audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md`](../audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md) | Early Oct 2026 architecture snapshot superseded by Phases 6–16 audits | `d2f6d08` | **Historical reference only** |
| `docs/SECURITY_AUDIT.md` | [`docs/archive/SECURITY_AUDIT.md`](./SECURITY_AUDIT.md) | [`docs/audit/deep_enterprise_audit/11_SECURITY_AUDIT.md`](../audit/deep_enterprise_audit/11_SECURITY_AUDIT.md), [`docs/PHASE15_SECURITY_REVIEW.md`](../PHASE15_SECURITY_REVIEW.md) | Early security supplement superseded by Phases 15–16 security validation audits | `d2f6d08` | **Historical reference only** |
| `docs/SECURITY.md` | [`docs/archive/SECURITY.md`](./SECURITY.md) | [`docs/audit/deep_enterprise_audit/11_SECURITY_AUDIT.md`](../audit/deep_enterprise_audit/11_SECURITY_AUDIT.md), [`docs/PHASE15_SECURITY_REVIEW.md`](../PHASE15_SECURITY_REVIEW.md) | Pre-multi-tenant security summary superseded by current security docs | `d2f6d08` | **Historical reference only** |
| `docs/AUTOMATION.md` | [`docs/archive/AUTOMATION.md`](./AUTOMATION.md) | [`docs/audit/deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md`](../audit/deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md), [`docs/PHASE13_UNIFIED_EXECUTION_ORCHESTRATION_AUDIT.md`](../PHASE13_UNIFIED_EXECUTION_ORCHESTRATION_AUDIT.md) | Preserves engine hook, event stream, run-config, and CSV history import overview referenced by `DEVELOPMENT.md` | `d2f6d08` | **Partially applicable (desktop agent engine hooks); superseded for server execution** |

---

## 2. Archived Partially Superseded Feature & Legacy CLI Config Docs (10 Files)

| Original Path | Archive Path | Replacement Documentation | Reason for Archival | Historical Commit | Current Applicability |
|---|---|---|---|---|---|
| `docs/config-personals.md` | [`docs/archive/config-personals.md`](./config-personals.md) | Inline comments in `config/personals.py` & SaaS Candidate Profile UI | Preserves legacy CLI bot personal config reference | `d2f6d08` | **Legacy CLI bot only** |
| `docs/config-questions.md` | [`docs/archive/config-questions.md`](./config-questions.md) | Inline comments in `config/questions.py` & SaaS Common Answers | Preserves legacy CLI bot question config reference | `d2f6d08` | **Legacy CLI bot only** |
| `docs/config-search.md` | [`docs/archive/config-search.md`](./config-search.md) | Inline comments in `config/search.py` & SaaS Job Preferences | Preserves legacy CLI bot job-search config reference | `d2f6d08` | **Legacy CLI bot only** |
| `docs/config-secrets.md` | [`docs/archive/config-secrets.md`](./config-secrets.md) | Inline comments in `config/secrets.py` & Admin AI Settings | Preserves legacy CLI bot secret-file structure guide | `d2f6d08` | **Legacy CLI bot only** |
| `docs/config-settings.md` | [`docs/archive/config-settings.md`](./config-settings.md) | Inline comments in `config/settings.py` & SaaS Automation controls | Preserves legacy CLI bot run-settings reference | `d2f6d08` | **Legacy CLI bot only** |
| `docs/configuration.md` | [`docs/archive/configuration.md`](./configuration.md) | `config/_overrides.py` & `user_config.json` desktop/panel flow | Preserves legacy config precedence overview | `d2f6d08` | **Legacy CLI bot only** |
| `docs/AGENT_WINDOWS.md` | [`docs/archive/AGENT_WINDOWS.md`](./AGENT_WINDOWS.md) | [`docs/audit/deep_enterprise_audit/06_DESKTOP_AGENT_AUDIT.md`](../audit/deep_enterprise_audit/06_DESKTOP_AGENT_AUDIT.md), [`docs/INSTALLER.md`](../INSTALLER.md) | Preserves detailed PyInstaller & legacy Windows agent distribution troubleshooting | `d2f6d08` | **Historical Windows agent reference** |
| `docs/MOCK_INTERVIEW.md` | [`docs/archive/MOCK_INTERVIEW.md`](./MOCK_INTERVIEW.md) | [`docs/audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md`](../audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md) | Preserves candidate mock interview feature flow & limit notes | `d2f6d08` | **Feature reference (verify against current models)** |
| `docs/MOCK_INTERVIEW_BEHAVIOR.md` | [`docs/archive/MOCK_INTERVIEW_BEHAVIOR.md`](./MOCK_INTERVIEW_BEHAVIOR.md) | [`docs/audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md`](../audit/deep_enterprise_audit/04_CANDIDATE_AND_INSTITUTE_WORKFLOWS.md) | Preserves on-camera behavioral analysis criteria | `d2f6d08` | **Feature reference** |
| `docs/INSTITUTE_OUTREACH.md` | [`docs/archive/INSTITUTE_OUTREACH.md`](./INSTITUTE_OUTREACH.md) | [`docs/audit/deep_enterprise_audit/03_ADMIN_AND_AGENT_WORKFLOWS.md`](../audit/deep_enterprise_audit/03_ADMIN_AND_AGENT_WORKFLOWS.md) | Preserves admin Firecrawl / WhatsApp outreach workflow details | `d2f6d08` | **Feature reference** |

---

## 3. Accepted Superseded Documentation Deletions (20 Files — Recoverable via `git show d2f6d08:<path>`)

| Original Path | Archive Path | Replacement Documentation | Reason for Deletion | Historical Commit | Current Applicability |
|---|---|---|---|---|---|
| `CONTRIBUTING.md` | None (Git history) | [`docs/WAVE0_GOVERNANCE_HANDOFF.md`](../WAVE0_GOVERNANCE_HANDOFF.md) | Referenced obsolete `community-version` / AGPL contribution flow | `d2f6d08` | **Obsolete** |
| `docs/API.md` | None (Git history) | FastAPI OpenAPI (`/api/docs`) & `docs/audit/deep_enterprise_audit/*` | Point-in-time API snapshot from pre-Phase-6 schema | `d2f6d08` | **Superseded** |
| `docs/API_INVENTORY.md` | None (Git history) | `docs/audit/deep_enterprise_audit/*` & router sources | Point-in-time endpoint table superseded by Phases 6–14 | `d2f6d08` | **Superseded** |
| `docs/AUDIT_FINDINGS.md` | None (Git history) | [`docs/audit/deep_enterprise_audit/15_PRODUCTION_GAPS.md`](../audit/deep_enterprise_audit/15_PRODUCTION_GAPS.md) | Legacy findings template superseded by gap register | `d2f6d08` | **Superseded** |
| `docs/AUTOMATION_AUDIT.md` | None (Git history) | [`docs/audit/deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md`](../audit/deep_enterprise_audit/07_NAUKRI_LINKEDIN_AUTOMATION.md) | Legacy automation snapshot superseded by deep audit | `d2f6d08` | **Superseded** |
| `docs/DATABASE.md` | None (Git history) | [`docs/audit/deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md`](../audit/deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md) | Outdated table summary (`0040`-era); references updated | `d2f6d08` | **Superseded** |
| `docs/DATABASE_AUDIT.md` | None (Git history) | [`docs/audit/deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md`](../audit/deep_enterprise_audit/12_DATABASE_AND_INTEGRITY.md) | Outdated database audit superseded by deep audit | `d2f6d08` | **Superseded** |
| `docs/MOCK_INTERVIEW_IMPLEMENTATION_PLAN.md` | None (Git history) | [`docs/MASTER_PROJECT_PLAN.md`](../MASTER_PROJECT_PLAN.md) | Completed early mock interview work-package tracker | `d2f6d08` | **Superseded** |
| `docs/OUTREACH_SCRAPE_OVERHAUL.md` | None (Git history) | [`docs/PHASE9_JOB_DISCOVERY_SOURCE_INTEGRATION_AUDIT.md`](../PHASE9_JOB_DISCOVERY_SOURCE_INTEGRATION_AUDIT.md) | Early scrape overhaul plan superseded by Phase 9 discovery hardening | `d2f6d08` | **Superseded** |
| `docs/P0_LAUNCH_CHECKLIST.md` | None (Git history) | [`docs/PHASE15_1_PRODUCTION_READINESS_CLOSURE_AUDIT.md`](../PHASE15_1_PRODUCTION_READINESS_CLOSURE_AUDIT.md) | Early P0 checklist superseded by Phase 15–16 launch gates | `d2f6d08` | **Superseded** |
| `docs/PENDING_PARTIAL_WORK.md` | None (Git history) | [`docs/MASTER_PLAN_TRACEABILITY.md`](../MASTER_PLAN_TRACEABILITY.md), [`docs/BACKLOG.md`](../BACKLOG.md) | Oct 2026 pending snapshot superseded by Master Plan traceability | `d2f6d08` | **Superseded** |
| `docs/PRODUCTION_READINESS.md` | None (Git history) | [`docs/PHASE16_FINAL_INFRASTRUCTURE_READINESS_AUDIT.md`](../PHASE16_FINAL_INFRASTRUCTURE_READINESS_AUDIT.md) | Early readiness stub superseded by Phase 16 audits | `d2f6d08` | **Superseded** |
| `docs/SAAS_ROADMAP.md` | None (Git history) | [`docs/MASTER_PROJECT_PLAN.md`](../MASTER_PROJECT_PLAN.md) | Pre-Master-Plan draft roadmap replaced by authoritative v1.0 plan | `d2f6d08` | **Superseded** |
| `docs/SECURITY_CHECKLIST.md` | None (Git history) | [`docs/PHASE15_SECURITY_REVIEW.md`](../PHASE15_SECURITY_REVIEW.md), [`docs/audit/deep_enterprise_audit/11_SECURITY_AUDIT.md`](../audit/deep_enterprise_audit/11_SECURITY_AUDIT.md) | Legacy agent checklist superseded by Phase 15–16 security validation | `d2f6d08` | **Superseded** |
| `docs/SECURITY_SIGNOFF_TEMPLATE.md` | None (Git history) | [`docs/monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md`](../monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md) | Blank early sign-off template superseded by formal approval packet | `d2f6d08` | **Superseded** |
| `docs/SITE_AUDIT.md` | None (Git history) | [`docs/SITE_AUDIT_COMPARE.md`](../SITE_AUDIT_COMPARE.md) | Legacy manual checklist superseded by `SITE_AUDIT_COMPARE.md` | `d2f6d08` | **Superseded** |
| `docs/TESTING_REPORT.md` | None (Git history) | [`docs/audit/deep_enterprise_audit/14_END_TO_END_TEST_RESULTS.md`](../audit/deep_enterprise_audit/14_END_TO_END_TEST_RESULTS.md), [`docs/audit/PHASE17_1_FINAL_GIT_CLOSURE.md`](../audit/PHASE17_1_FINAL_GIT_CLOSURE.md) | Oct 2026 point-in-time test counts | `d2f6d08` | **Superseded** |
| `docs/WINDOWS_SETUP.md` | None (Git history) | [`docs/DEVELOPMENT.md`](../DEVELOPMENT.md) | Hardcoded obsolete `C:\xampp\htdocs\applyxainew` path; duplicated `DEVELOPMENT.md` | `d2f6d08` | **Superseded** |
| `docs/install.md` | None (Git history) | [`docs/DEVELOPMENT.md`](../DEVELOPMENT.md), [`docs/INSTALLER.md`](../INSTALLER.md) | Legacy CLI bot manual install stub | `d2f6d08` | **Superseded** |
| `docs/support.md` | None (Git history) | `support@applyxai.com` & in-app help | Outdated legacy community discussion/social links | `d2f6d08` | **Superseded** |
