# Phase 17.1 — Commit Approval Packet & M17.2 Handoff

**Date:** 2026-12-03  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Branch:** `socialapp` @ `d2f6d08`  
**Release:** `1.2.22` (unchanged) · **Alembic Head:** `0052` · **Monetization Phase 2:** **NO-GO**  
**Recoverable Backup:** `D:\backups\applyxainew\phase17_1_pre_remediation_20261203` (`320` files verified, `0` SHA-256 mismatches)  
**Owner Action Required:** Review and sign off on Slices 1–11, the `16` CRLF-noop files, the `47` deleted documentation files, and the `22` scratch artifacts before any `git commit` or cleanup runs.

---

## 1. Pre-Commit Safety Checklist

- [x] Verified repo path (`D:\xampp\htdocs\applyxainew`), branch (`socialapp`), and `HEAD` (`d2f6d08`).
- [x] Created and SHA-256-verified recoverable local backup on `D:` before modifying source files (`0` secrets, `0` DBs).
- [x] Reconciled all `394` expanded paths (`322` `git status --short` entries) 1-to-1 with zero ungrouped files.
- [x] Full regression suites executed post-remediation with **0 failures**, **0 teardown errors**, and **0 leaked event loops**.
- [ ] **Owner approval granted** to normalize CRLF-only files, execute Slices 1–11, apply `.gitignore` rules, and handle the `47 D` doc deletions / `22` scratch artifacts.

---

## 2. Dependency-Ordered Commit Slices (309 Active Files)

> **Important dependency constraint:** `Slice 9` contains shared application wiring hubs (`backend/app/main.py`, `backend/app/models/__init__.py`, `backend/app/models/enums.py`, `backend/app/core/config.py`, `backend/app/worker.py`, `frontend/src/App.tsx`, `frontend/src/layouts/AppShell.tsx`, `frontend/src/services/endpoints.ts`, `frontend/src/types.ts`) that already import modules from **Slices 2–8**. Therefore:
> - **Wave A (`Slice 1`, `Slice 10`)** is standalone and immediately runnable/testable.
> - **Wave B (`Slices 2–8`)** adds the Alembic chain (`0041`–`0052`) and modular models/services/APIs/pages.
> - **Wave C (`Slice 9`, `Slice 11`)** wires the hubs, staging Docker/Nginx hardening, and M17.1 test/reliability fixes. All tests pass once Wave B + Wave C are committed.

---

### Slice 1 — Documentation & Governance (`143` files)

Updates `docs/BACKLOG.md`, `docs/README.md`, and adds Master Plan, Traceability, Wave 0 handoff, Phase 6–17.0 audits, and `docs/monetization/*` (`docs/audit/PHASE17_1_*` and `docs/planning/PHASE17_1_*` are listed in Slice 11).

- **Tracked modified (`2`):** `docs/BACKLOG.md`, `docs/README.md`
- **Untracked (`141`):**
  - `docs/ApplyX_AI_Master_Project_Plan_v1.docx`, `docs/COMMIT_SLICES.md`, `docs/DIRTY_TREE_SNAPSHOT_20261107.txt`, `docs/MASTER_PLAN_IMPLEMENTATION_CHANGELOG.md`, `docs/MASTER_PLAN_TRACEABILITY.md`, `docs/MASTER_PROJECT_PLAN.md`, `docs/MULTI_TENANT_EXISTING_SYSTEM_AUDIT.md`, `docs/MULTI_TENANT_TARGET_ARCHITECTURE.md`, `docs/SITE_AUDIT_COMPARE.md`, `docs/WAVE0_GOVERNANCE_HANDOFF.md`
  - `docs/PHASE6_EDGE_RUNBOOK.md` through `docs/PHASE16_TENANT_STAGING_VALIDATION.md` (`86` top-level `docs/PHASE*.md` files)
  - `docs/audit/` (`30` files: `PHASE16_4_*`, `PHASE17_0_DEVELOPMENT_READINESS.md`, `deep_enterprise_audit/00_*`–`16_*`)
  - `docs/monetization/` (`16` files)
  - `docs/planning/PHASE17_IMPLEMENTATION_PLAN.md` (`1` file)

---

### Slice 2 — Monetization Phase 1 (`23` files)

Catalogue, entitlements, pricing admin, internal staff permissions (feature flags off by default; Phase 2 checkout remains NO-GO).

- **Alembic:** `backend/alembic/versions/20261107_0041_monetization_catalogue_staff.py`
- **Backend (`14`):** `backend/app/models/monetization.py`, `backend/app/schemas/monetization.py`, `backend/app/schemas/auth.py` (` M`), `backend/app/services/catalogue_service.py`, `backend/app/services/entitlement_service.py`, `backend/app/services/pricing_admin_service.py`, `backend/app/services/pricing_service.py`, `backend/app/services/staff_service.py`, `backend/app/services/workspace.py` (` M`), `backend/app/api/admin_catalogue.py`, `backend/app/api/admin_staff.py`, `backend/app/api/catalogue.py`, `backend/app/api/staff.py`, `backend/tests/test_monetization_phase1.py`
- **Frontend (`8`):** `frontend/src/pages/admin/Catalogue.tsx`, `frontend/src/pages/admin/Staff.tsx`, `frontend/src/pages/app/Catalogue.tsx`, `frontend/src/pages/internal/Pages.tsx`, `frontend/src/auth/monetizationGuards.test.tsx`, `frontend/src/auth/session.tsx` (` M`), `frontend/src/features/auth/LoginScreen.tsx` (` M`), `frontend/src/components/components.test.tsx` (` M`)

---

### Slice 3 — Multi-Tenant Architecture (`28` files)

Institute domain verification, DNS/TLS edge routing, hostname middleware, tenant context, and tenant-isolated cookies/security. *(Note: `backend/app/services/domain_service.py` & `backend/tests/test_admin_domains.py` were updated in M17.1 for challenge ordering and are listed in Slice 11; commit before or with Slice 11.)*

- **Alembic:** `backend/alembic/versions/20261202_0042_institute_domains.py`
- **Backend (`23`):** `backend/app/models/domain.py`, `backend/app/schemas/domain.py`, `backend/app/schemas/institute.py` (` M`), `backend/app/core/hostname_middleware.py`, `backend/app/core/cookies.py` (` M`), `backend/app/core/security.py` (` M`), `backend/app/api/admin_domains.py`, `backend/app/api/institute.py` (` M`), `backend/app/services/institute_service.py` (` M`), `backend/app/services/domain_dns.py`, `backend/app/services/domain_names.py`, `backend/app/services/edge_dns.py`, `backend/app/services/edge_proxy.py`, `backend/app/services/edge_service.py`, `backend/app/services/edge_tls.py`, `backend/app/services/hostname_resolver.py`, `backend/app/services/tenant_context.py`, `backend/tests/test_domain_names.py`, `backend/tests/test_edge_infrastructure.py`, `backend/tests/test_hostname_resolver.py`, `backend/tests/test_institute_domains.py`, `backend/tests/test_institute_partner.py` (` M`), `backend/tests/test_tenant_enforcement.py`
- **Frontend (`4`):** `frontend/src/pages/admin/InstituteDomains.tsx`, `frontend/src/pages/admin/Domains.test.tsx`, `frontend/src/pages/admin/Orgs.tsx` (` M`), `frontend/src/pages/admin/Admin.test.tsx` (` M`)

---

### Slice 4 — Browser Execution Foundation (`6` files)

- `backend/alembic/versions/20261202_0043_browser_executions.py`
- `backend/app/models/browser.py`
- `backend/app/api/browser_executions.py`
- `backend/app/services/browser_execution_service.py`
- `backend/app/services/browser_isolation.py`
- `backend/tests/test_browser_executions.py`

---

### Slice 5 — Job Discovery & Hardening (`11` files)

- `backend/alembic/versions/20261202_0044_job_discovery.py`
- `backend/alembic/versions/20261202_0045_discovery_hardening.py`
- `backend/app/models/discovery.py`
- `backend/app/models/job.py` (` M`)
- `backend/app/api/admin_job_sources.py`
- `backend/app/api/jobs.py` (` M`)
- `backend/app/services/job_discovery.py`
- `backend/app/services/job_match.py`
- `backend/app/services/outbound_fetch.py`
- `backend/tests/test_discovery_hardening.py`
- `backend/tests/test_job_discovery.py`

---

### Slice 6 — Candidate Application Preparation (`8` files)

- `backend/alembic/versions/20261202_0046_application_preparations.py`
- `backend/alembic/versions/20261202_0047_preparation_approval_uniqueness.py`
- `backend/app/models/application_preparation.py`
- `backend/app/api/application_preparations.py`
- `backend/app/services/application_preparation_service.py`
- `backend/app/services/resume_service.py` (` M`)
- `backend/tests/test_application_preparation.py`
- `frontend/src/pages/app/Preparations.tsx`

---

### Slice 7 — Unified Execution Engine (`13` files)

- `backend/alembic/versions/20261202_0048_application_execution.py`
- `backend/alembic/versions/20261202_0049_playwright_runtime.py`
- `backend/alembic/versions/20261202_0050_unified_execution_states.py`
- `backend/alembic/versions/20261202_0051_execution_event_actors.py`
- `backend/app/models/application_execution.py`
- `backend/app/api/application_executions.py`
- `backend/app/services/application_execution_service.py`
- `backend/app/services/execution_orchestrator.py`
- `backend/app/services/mock_destination.py`
- `backend/app/services/playwright_worker_service.py`
- `backend/tests/test_application_execution.py`
- `backend/tests/test_execution_cancellation.py`
- `frontend/src/pages/executions/Pages.tsx`

---

### Slice 8 — Destination Integrations (`4` files)

- `backend/alembic/versions/20261203_0052_destination_permissions.py`
- `backend/app/services/destination_adapters.py`
- `backend/app/services/destination_integration_service.py`
- `backend/tests/test_destination_integration.py`

---

### Slice 9 — Staging Infrastructure, Shared App Hubs & Operational Hardening (`53` files)

- **Root / Docker / Staging Config (`19`):** `.dockerignore`, `.env.example` (` M`), `.gitattributes`, `.gitignore` (` M`), `backend/Dockerfile.staging`, `backend/requirements.txt` (` M`), `backend/docker/__init__.py`, `backend/docker/postgres-entrypoint.sh`, `backend/docker/redis-entrypoint.sh`, `backend/docker/redis-healthcheck.sh`, `backend/docker/staging_entrypoint.py`, `backend/docker/staging_secrets.py`, `backend/docker/worker_healthcheck.py`, `deploy/secrets/README.md`, `deploy/staging.env.example`, `docker-compose.yml` (` M`), `docker-compose.staging.yml`, `scripts/nginx/applyxai-edge.prepared.conf`, `scripts/nginx/staging.prepared.conf`
- **Backend Shared Hubs, Operational Hardening & Tests (`28`):** `backend/alembic/env.py` (` M`), `backend/app/api/admin.py` (` M`), `backend/app/api/admin_outreach.py` (` M`), `backend/app/api/deps.py` (` M`), `backend/app/api/health.py` (` M`), `backend/app/api/internal_outreach.py` (` M`), `backend/app/core/config.py` (` M`), `backend/app/core/database.py` (` M`), `backend/app/core/startup_validation.py`, `backend/app/main.py` (` M`), `backend/app/models/__init__.py` (` M`), `backend/app/models/admin.py` (` M`), `backend/app/models/enums.py` (` M`), `backend/app/services/admin_service.py` (` M`), `backend/app/services/ai_service.py` (` M`), `backend/app/services/mock_interview_feedback_jobs.py` (` M`), `backend/app/services/operational_alerts.py`, `backend/app/services/platform_settings_service.py` (` M`), `backend/app/worker.py` (` M`), `backend/tests/conftest.py` (` M`), `backend/tests/test_automation_api.py` (` M`), `backend/tests/test_email_isolation.py`, `backend/tests/test_feedback_dispatch.py`, `backend/tests/test_migrations.py` (` M`), `backend/tests/test_mock_interview_unlimited_emails.py` (` M`), `backend/tests/test_operational_alerts.py`, `backend/tests/test_production_readiness.py`, `backend/tests/test_statement_timeout.py`
- **Frontend Shared Hubs & Outreach Helper (`6`):** `frontend/src/App.tsx` (` M`), `frontend/src/components/AdminOutreachAssistant.tsx` (` M`), `frontend/src/layouts/AppShell.tsx` (` M`), `frontend/src/lib/helpers.test.ts` (` M`), `frontend/src/services/endpoints.ts` (` M`), `frontend/src/types.ts` (` M`)

---

### Slice 10 — Desktop Packaging, Upload Scripts & Root Engine (`9` files)

*(Standalone — note `desktop/src/apiBackendStore.ts`, `desktop/src/autoUpdate.ts`, `frontend/src/components/DesktopServerStatus.tsx`, `scripts/fetch_chromedriver.ps1`, `automation/sources/challenges.py`, `tests/test_challenges.py`, `tests/test_manual_login_retry.py`, `tests/test_naukri_apply_loop.py` had `0` diff lines and are separated into the CRLF Hygiene group below.)*

- `build/applyxai_agent_worker.spec` (` M`)
- `scripts/upload_agent.ps1` (` M`)
- `scripts/upload_desktop_chunks.ps1` (`??`)
- `scripts/upload_desktop_until_done.ps1` (`??`)
- `modules/open_chrome.py` (` M`)
- `runAiBot.py` (` M`)
- `automation/linkedin_cards.py` (`??`)
- `tests/test_driver_arch.py` (` M`)
- `tests/test_linkedin_cards.py` (`??`)

---

### Slice 11 — M17.1 Test Reliability Corrections & Deliverables (`11` files)

- `backend/tests/test_auth_api.py` (` M`) — M17.1-B `httpx2` cookie replacement & 8 refresh-security scenarios
- `backend/app/services/playwright_runtime.py` (`??`) — M17.1-C driver/loop/temp-dir cleanup guarantees
- `backend/app/playwright_worker.py` (`??`) — M17.1-C `finally: runtime.shutdown()`
- `backend/tests/test_playwright_runtime.py` (`??`) — M17.1-C Chromium-missing skip gating, UTF-8 decoding, 6 lifecycle regression tests
- `backend/tests/test_staging_container_config.py` (`??`) — M17.1-D Docker CLI/Compose check + 3 unit tests
- `backend/app/services/domain_service.py` (`??`) — deterministic challenge priority ordering in `_current_challenge()`
- `backend/tests/test_admin_domains.py` (`??`) — identical-timestamp challenge regression test
- `docs/audit/PHASE17_1_WORKSPACE_AND_TEST_RELIABILITY.md` (`??`)
- `docs/audit/PHASE17_1_GIT_RECONCILIATION.md` (`??`)
- `docs/audit/PHASE17_1_DEPENDENCY_BASELINE.md` (`??`)
- `docs/planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md` (`??`)

---

## 3. Hold Queues Requiring Explicit Owner Decision

### A. CRLF / Stat-Only Files (`16` tracked ` M` files with `0` diff lines)
- [ ] Approve refreshing Git index / normalizing line endings on the `16` zero-diff files listed in `docs/audit/PHASE17_1_GIT_RECONCILIATION.md` §2.3 without staging phantom diffs.

### B. Pending Documentation Deletions (`47 D` files)
- [ ] **Option B1 (Recommended):** Restore the **12 unique/referenced docs** (`README.md`, `desktop/README.md`, `tests/fixtures/linkedin_profile/README.md`, `docs/contributor-consent/contributors.md`, `docs/legal.md`, `docs/RELEASE_VERSION.md`, `docs/DEVELOPMENT.md`, `docs/BILLING.md`, `docs/PRODUCTION_OPS.md`, `docs/EMAIL.md`, `docs/PARTNER_PAYOUT.md`, plus retarget or retain the **5 active-audit-linked docs** `AUDIT.md`, `ARCHITECTURE_AUDIT.md`, `SECURITY_AUDIT.md`, `SECURITY.md`, `AUTOMATION.md`), and commit deletion of only the **30 superseded/obsolete docs** (or archive under `docs/archive/`).
- [ ] **Option B2:** Restore all `47` deletions via targeted path checkout from `d2f6d08` (never bulk restore).
- [ ] **Option B3:** Commit all `47` deletions (requires updating `scripts/update_server.sh`, `scripts/verify_production_ops.sh`, `frontend/src/services/api.ts`, `frontend/src/features/LinkedInCapturedQuestions.tsx`, and Phase 10–16 doc links).

### C. Scratch Artifacts (`22` untracked paths) & `.gitignore`
- [ ] Approve deleting `.tmp-asar-extract/` (`18`), `celerybeat-schedule.{bak,dat,dir}` (`3`), and `frontend/test-results/.last-run.json` (`1`) after adding `.tmp-asar-extract/`, `celerybeat-schedule*`, `frontend/test-results/`, and `playwright-report/` to `.gitignore`.

---

## 4. M17.2 Prerequisites (Do Not Start Until Approved)

1. Owner decision & execution of approved Git commit slices (`1–11`) and doc deletion / scratch cleanup dispositions.
2. Provision isolated disposable PostgreSQL instance (`TEST_POSTGRES_URL`) — **never** `Applyxaipro` port `5434`.
3. Provision Docker Engine + Compose v2 on CI/staging validation environment (`REQUIRE_DOCKER_VALIDATION=1`).
4. Install Playwright Chromium (`python -m playwright install chromium`) in staging/CI test image to run the `4` skipped live-browser tests.
5. Lock Python dependencies (`requirements.lock`) and align Node.js / `desktop/package-lock.json` cleanly ahead of staging smoke validation.

---

## 5. Owner Sign-Off Block

| Decision Item | Approved Option | Approver | Date | Notes |
|---|---|---|---|---|
| Commit Slices `1–11` (`309` files) | `[ ] Approve Wave A/B/C  [ ] Modify` | | | |
| CRLF-No-Op Refresh (`16` files) | `[ ] Approve  [ ] Hold` | | | |
| Doc Deletions (`47 D` files) | `[ ] B1  [ ] B2  [ ] B3` | | | |
| Scratch Cleanup & `.gitignore` (`22` files) | `[ ] Approve  [ ] Hold` | | | |
| Authorize Proceed to **M17.2** | `[ ] GO  [ ] HOLD` | | | |
