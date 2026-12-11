# ApplyX AI — Phase 17 Implementation Plan

**Date:** 2026-12-03  
**Baseline:** `socialapp` @ `d2f6d08` (+ uncommitted Phases 1–16.4 tree, Alembic `0052`)  
**Readiness Audit:** [`docs/audit/PHASE17_0_DEVELOPMENT_READINESS.md`](../audit/PHASE17_0_DEVELOPMENT_READINESS.md)  
**Authoritative Roadmaps Reconciled (not replaced):**
- [`docs/MASTER_PROJECT_PLAN.md`](../MASTER_PROJECT_PLAN.md) (Stages 0–8) & [`docs/MASTER_PLAN_TRACEABILITY.md`](../MASTER_PLAN_TRACEABILITY.md) (`MP-IDs`)
- [`docs/BACKLOG.md`](../BACKLOG.md) (Waves 0–4), [`docs/WAVE0_GOVERNANCE_HANDOFF.md`](../WAVE0_GOVERNANCE_HANDOFF.md), [`docs/COMMIT_SLICES.md`](../COMMIT_SLICES.md)
- [`docs/monetization/PHASE_2_GATE_CLOSURE_REVIEW.md`](../monetization/PHASE_2_GATE_CLOSURE_REVIEW.md) & [`docs/monetization/OPEN_DECISIONS.md`](../monetization/OPEN_DECISIONS.md)
- [`docs/audit/deep_enterprise_audit/16_FINAL_IMPLEMENTATION_ROADMAP.md`](../audit/deep_enterprise_audit/16_FINAL_IMPLEMENTATION_ROADMAP.md)
- [`docs/MULTI_TENANT_TARGET_ARCHITECTURE.md`](../MULTI_TENANT_TARGET_ARCHITECTURE.md) & Phases 8–16.4 closure audits

---

## 1. Existing roadmap reconciliation

Because no separate "Phase 17" specification exists in `docs/` (all Phase 16.x documents marked Phase 17 on hold pending storage/staging gates), Phase 17 organizes the remaining **Master Plan Waves 0–4** and **Phases 8–16.4 open closures** into an ordered, gate-respecting engineering plan without bypassing any human governance gate:

- **Hard governance gates preserved:**
  - **Monetization Phase 2 (`orders`, `/api/orders` checkout)** stays **BLOCKED** until Forms A–F (`PHASE_2_HUMAN_APPROVAL_PACKET.md`) and `OD-01`/`OD-05` are signed.
  - **Protected execution/discovery/tenant flags** (`JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, `DESTINATION_INTEGRATIONS_ENABLED`) stay **`false` by default** until their staging/security acceptance gates pass.
  - **Production deployment** remains **unauthorized**.

---

## 2. Consolidated gap inventory

### 2.1 Pending features (from Master Plan & Phase audits)

| Source / ID | Pending Feature | Current State |
| --- | --- | --- |
| `MP-S1` / `MP-PORT-05` | Internal Agent Staff Admin Grant UI | Backend `/api/admin/staff*` & `/api/staff/*` implemented (`0041`); admin staff-grant UX still partial / awaiting Phase 1 Form A acceptance. |
| `MP-S2` / `MP-MON-05`–`10` | Monetization Phase 2 Order-First Checkout | **Blocked** (Form F unsigned). No `orders`, `order_items`, `order_events`, or `/api/orders` routes in tree. |
| `MP-S3` / `MP-MON-14` | Financial Integrity (double-entry ledger, refunds, payouts, reconciliation) | `NOT_STARTED` (gated after `MP-S2` + `OD-12`/`OD-14`/`OD-15`). |
| `MP-S5` / `MP-CH-06` | AI Career Manager & Specialist Workforce Registry | `NOT_STARTED` (services exist per task; no worker registry, budgets, prompt/tool versioning, or cost caps). |
| `MP-S6` / Phase 14 | Live Authorized Destination Execution & Receipt Reconciliation | Mock destination `mock.applyxai.test` only; real API/OAuth/portal/browser adapters raise `DESTINATION_BLOCKED`; no token refresh or receipt reconciliation; `submitted` has no live writer. |
| `MP-S6` / `MP-WS-08` | Learning, Courses & Assessments | Mock/live interviews implemented; course catalogue and learning paths `NOT_STARTED`. |
| `MP-WS-07` / §6.3, §7.5 | Mail Manager (OAuth) & ApplyX Connect | Notifications & WhatsApp outreach exist; candidate recruiter Mail Manager OAuth and ApplyX Connect unified inbox `NOT_STARTED`. |
| `MP-S7` / `OD-18` | CRM unification (`OD-18`); Employer contracts (`MP-MON-12`); Discounts (`MP-MON-03`) | **OD-18 PARTIAL (narrow):** outreach/company/partner silos already exist — remaining = map policy + shared email/WhatsApp opt-out (no new CRM). **MP-MON-12** and **MP-MON-03** are **CLOSED — OUT OF SCOPE** (2026-12-08 owner decisions). |
| `AUDIT-DEEP-006` | Native Android Application | Zero `android/` or Kotlin source in repo; requires greenfield build or formal product descope. |

### 2.2 Incomplete implementations

- **Multi-tenant cutover (`MULTI_TENANT_TARGET_ARCHITECTURE.md`):** `TENANT_ENFORCEMENT` defaults `false`; PostgreSQL RLS (`app.institute_id` transaction-local setting + pool reset proof) not yet implemented; cross-host one-time code `login-as` redemption not finalized; wildcard edge gate (`POST /api/admin/edge/install-check`) stays blocked (`WILDCARD_CERTIFICATE_REQUIRED`).
- **Job discovery (`PHASE9` / `0044`–`0045`):** Only RSS/Atom fixture paths validated; no live authorized feed validated; LinkedIn/Naukri permanently disabled in discovery; `discover_jobs` beat task returns `0` when `JOB_DISCOVERY_ENABLED=false`.
- **Browser infrastructure (`PHASE8` / `0043` & `PHASE12` / `0049`):** `PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER=1`; concurrent capacity beyond 10 synthetic contexts and memory enforcement under Linux cgroups remain unvalidated.
- **Alert deduplication (`PHASE16_1`):** `operational_alerts.py` uses process-local 60s memory dedupe; multi-worker Redis-backed dedupe and persistent alert sink (beyond local JSONL) remain unbuilt.
- **Desktop packaging drift:** `dist\win-unpacked\resources\agent-worker*.exe` (`75,639,518` bytes, Oct 30) does not match `dist\agent-worker-v1.2.22.exe` (`78,345,225` bytes, Dec 1); `agent/VERSION.txt` (`1.1.8`) and `desktop/package-lock.json` (`1.2.21`) drift from `VERSION` (`1.2.22`); no `dist/latest.yml` auto-update manifest.
- **AI token/cost accounting (`AUDIT-DEEP-009` / `PHASE10_2`):** Gateway discards usage blocks and has no retry/circuit-breaker or per-tenant/per-candidate budget enforcement.

### 2.3 Known bugs & test failures (observed in Phase 17.0)

1. **`test_auth_api.py::test_reused_refresh_token_revokes_every_session` (`assert 200 == 401`):** Under `httpx==0.29.0`, `TestClient` stores cookies on `domain="testserver.local"`, so `api.cookies.set(REFRESH_COOKIE, stolen, path="/api/auth")` adds a duplicate cookie with `domain=""` rather than replacing the newer refresh token. Fails identically under `APP_ENV=test` and `development`.
2. **`test_playwright_runtime.py` event-loop leak on launch failure:** When Playwright Chromium is absent, `sync_playwright().start()` leaves a running `ProactorEventLoop` in the pytest process, causing cascading `RuntimeError: Cannot close a running event loop` failures and teardown errors in `test_tailored_resume_limits.py` (which passes 5/5 in isolation). Also causes `UnicodeDecodeError` (`cp1252`) in subprocess reader thread on `test_worker_process_completes_one_mock` on Windows.
3. **`test_staging_container_config.py::test_rendered_compose_config_hides_secret_values_and_internal_ports`:** Calls `subprocess.run(["docker", "compose", "version"])` without catching `FileNotFoundError` when the `docker` binary is absent (crashes instead of calling `pytest.skip`).
4. **Broken launcher path after C:→D: move:** `dist\ApplyXAI-Launch.bat` hardcodes `C:\xampp\htdocs\applyxainew` (non-existent on this workstation).

### 2.4 Technical debt

- **320-path dirty working tree:** Mixes tracked doc deletions (47 files incl. `README.md`, `CONTRIBUTING.md`), Phases 1–16.4 implementations (83 untracked backend files, 96 untracked docs), root runtime/scratch artifacts (`celerybeat-schedule.*`, `.tmp-asar-extract/`), and `frontend/test-results/`.
- **Dependency pinning & parity:** `backend/requirements.txt` uses wide upper bounds (`httpx>=0.27,<1`, etc.) without a lockfile; local Node `v26.13.0` differs from CI Node `22`.
- **SQLite vs PostgreSQL schema drift (`test_migrations.py`):** Historical migration `0040` fails on SQLite (`NotImplementedError`), and `test_migrations.py` explicitly restricts full drift assertion to `user_profiles` while other tables carry incremental drift comments.
- **No load/capacity tests (`AUDIT-DEEP-030`):** No k6/Locust suite or queue-depth SLO benchmarks.

### 2.5 Security & production-readiness gaps

- **Production host drift (`AUDIT-DEEP-001`–`004`):** Historical audit on `applyxai.com` recorded `APP_ENV=development`, `PAYMENT_PROVIDER=null`, public `/api/docs` 200, and DB migration lag (`0040` vs repo head `0052`).
- **Malware scanning (`P15-03` / `AUDIT-DEEP-007`):** ClamAV daemon absent locally (`CLAMAV_HOST` empty) and unverified with EICAR against a live `clamd` container.
- **Container & staging hardening (`PHASE16_2R` / `PHASE16_3` / `PHASE16_4`):** `Dockerfile.staging` non-root `10001:10001`, secret-file entrypoint, worker health check, and loopback Nginx config remain **statically validated only** — no live Docker build/boot/restart/permission test has run; official Postgres/Redis/Nginx/ClamAV images in `docker-compose.staging.yml` still use mutable version tags (no digests) and lack `cap_drop`.
- **Edge TLS & DNS (`P15-02` / `PHASE6`):** Wildcard TLS (`*.applyxai.com` DNS-01) and live Nginx reload unexecuted; `scripts/nginx/applyxai-security-headers.conf` enforces HSTS `includeSubDomains`; CSP allows `'unsafe-inline'` styles.
- **Backup & external alerting (`AUDIT-DEEP-008`):** No scheduled PostgreSQL backup/off-site encryption or external HTTPS `ALERT_WEBHOOK_URL` delivery verified.
- **Code signing & AI SSRF:** Windows desktop installer is unsigned (`CSC_LINK` unset); admin-configured AI base URLs should use the `outbound_fetch` SSRF allowlist pattern.

### 2.6 Integration gaps

- Missing local Docker Engine + WSL, dedicated PostgreSQL (`TEST_POSTGRES_URL`), dedicated Redis/Celery runtime, and Playwright Chromium binary (`chromium-1255`).
- Playwright frontend E2E (`frontend/e2e/smoke.spec.ts`) unexecuted (missing Chromium + test credentials).
- Live AI smoke (`tests/test_ai_connections.py::test_openai_live`) skipped (`OPENAI_API_KEY` unset).
- No live authorized job-feed publisher or employer/OAuth destination credential verified.

---

## 3. Task dependencies and proposed implementation sequence

```text
M17.1 (Wave 0: Git slices, cleanup, test fixes)
   ├──▶ M17.2 (Local Infra Parity: Postgres, Redis, Playwright Chromium, Desktop launcher/versions)
   │       ├──▶ M17.3 (Phase 16.4 Runtime Validation & Staging Hardening [requires Docker Engine])
   │       └──▶ M17.4 (Multi-Tenant Edge & RLS Completion + Phase 14/9 Live Feed & Adapter Gate Prep)
   ├──▶ M17.5 (Wave 1/3 Gate Closure & Monetization Phase 2 [BLOCKED on Forms A–F])
   └──▶ M17.6 (Wave 2/4 Product Expansion: AI Workforce Registry, Cost Telemetry, Connect/CRM)
           └──▶ M17.7 (Stage 8 Stabilization: Load/Security/DR & Pre-GA Acceptance)
```

---

## 4. Phase 17 milestones

### Milestone M17.1 — Workspace Hygiene, Test Reliability & Source-Control Baseline *(Recommended First Milestone)*

- **Objective:** Eliminate dirty-tree risk (Wave 0 `W0-01`/`W0-02`), remove untracked scratch artifacts, and make the local/CI test suite 100% deterministic without changing product behavior.
- **Files and modules affected:**
  - Git working tree across `docs/`, `backend/`, `frontend/`, `desktop/`, `scripts/`, root `.tmp-asar-extract/`, `celerybeat-schedule.{bak,dat,dir}`, and 47 deleted docs (`README.md`, `CONTRIBUTING.md`, `docs/*.md`).
  - `backend/tests/test_auth_api.py` (cookie replacement helper in `test_reused_refresh_token_revokes_every_session`).
  - `backend/tests/test_playwright_runtime.py` & `backend/app/services/playwright_runtime.py` (guard loop cleanup + Windows UTF-8 subprocess decoding; skip or clean shutdown when Chromium binary missing).
  - `backend/tests/test_staging_container_config.py` (catch `FileNotFoundError` / `shutil.which("docker")` → `pytest.skip`).
  - `docs/COMMIT_SLICES.md`, `docs/BACKLOG.md`.
- **Implementation requirements:**
  1. Review the 47 deleted docs (`README.md`, `CONTRIBUTING.md`, etc.) with owner confirmation before staging deletions; relocate/delete `.tmp-asar-extract/` and `celerybeat-schedule.*` (and add `celerybeat-schedule.*` / `.tmp-asar-extract/` to `.gitignore`).
  2. Stage and commit the Phases 1–16.4 work in logical reviewable slices (Docs/Governance, Monetization Ph1, Multi-tenant Domains, Discovery/Preparation/Execution/Destinations, Staging Docker/Ops) without destructive git commands.
  3. Fix `test_auth_api.py:186` to clear or match `domain="testserver.local"` (or pin `httpx` compatibility cleanly after verifying cookie behavior under both `0.27` and `0.29`).
  4. Ensure `playwright_runtime.launch()` / `shutdown()` cleanly stops `playwright` if `chromium.launch()` raises, preventing asyncio loop leaks across tests, and decode worker subprocess output as UTF-8 (`encoding="utf-8", errors="replace"`).
  5. Guard `test_rendered_compose_config_hides_secret_values_and_internal_ports` with `shutil.which("docker")`.
- **Acceptance criteria:**
  - `git status` clean (or strictly limited to explicit deferred items).
  - `pytest backend/tests` exits `0` cleanly (skipping only env-gated Postgres/Docker/Chromium checks when unavailable, with zero cascading async errors).
  - `pytest tests` and `cd frontend && npm run typecheck && npm test` exit `0`.
- **Required tests:** Full `backend/tests`, full `tests`, `frontend` `typecheck` + `vitest`, `desktop` `tsc --noEmit`.
- **Risks:** Accidental staging of secrets (`.env`, `storage/applyxai.db`) or losing history if deletions are committed without review. Mitigate via slice-by-slice `git diff --cached` review.
- **Dependencies:** Owner sign-off on the 47 doc deletions (`Form E` in `PHASE_2_HUMAN_APPROVAL_PACKET.md`).

---

### Milestone M17.2 — Local Infrastructure Parity & Desktop Packaging Sync

- **Objective:** Restore full local testing parity (Playwright Chromium, isolated PostgreSQL `TEST_POSTGRES_URL`, isolated Redis/Celery, and accurate Desktop launcher/version metadata) without affecting unrelated workstation projects (`Applyxaipro`).
- **Files and modules affected:**
  - `dist/ApplyXAI-Launch.bat` (generated by `scripts/build_desktop.ps1`, currently hardcoded to `C:\xampp\htdocs\applyxainew` — fix generation / local copy without unnecessarily bumping `VERSION`).
  - `agent/VERSION.txt` (align `1.1.8` → `1.2.22` or formally deprecate per `AUDIT-DEEP-010`), `desktop/package-lock.json` (`1.2.21` → `1.2.22` sync).
  - `scripts/build_desktop.ps1` (ensure `win-unpacked` receives current `agent-worker-v1.2.22.exe` cleanly on next authorized build; note `latest.yml` auto-updater requirement).
  - Local dev environment config (dedicated `TEST_POSTGRES_URL` database/port and isolated Redis DB/port distinct from `Applyxaipro`'s `5434`/`6379`).
- **Implementation requirements:**
  1. Install Playwright Chromium (`venv\Scripts\python.exe -m playwright install chromium`) and verify `PLAYWRIGHT_BROWSERS_PATH` resolution in `applyxainew`.
  2. Provision an isolated disposable local PostgreSQL instance/database for `TEST_POSTGRES_URL` (e.g., port `5435`) and an isolated Redis instance/port (e.g., port `6380`) so Celery worker/beat and rate-limiter tests never touch `Applyxaipro`.
  3. Update `dist/ApplyXAI-Launch.bat` path or template guidance for `D:\xampp\htdocs\applyxainew` and resolve `agent/VERSION.txt` drift (`AUDIT-DEEP-010`).
  4. Document Node version alignment (`22.x` CI vs `26.x` local) and run Playwright frontend E2E `smoke.spec.ts` against a dedicated test user in SQLite/dev DB.
- **Acceptance criteria:**
  - `test_migrations.py[postgresql]`, `test_statement_timeout.py`, and all 9 tests in `test_playwright_runtime.py` pass (`0` failures, `0` skips).
  - Frontend `npm run test:e2e` passes against local API+Vite.
  - Local Celery worker + beat runs one heartbeat tick against isolated Redis without touching `Applyxaipro`.
- **Required tests:** `test_migrations.py`, `test_statement_timeout.py`, `test_playwright_runtime.py`, `frontend` `npm run test:e2e`, `tests/test_packaging.py`, `tests/test_agent_credentials.py`.
- **Risks:** Port collisions with `Applyxaipro` (`5434`, `6379`, `8000`). Mitigate by explicit non-conflicting ports and verifying `netstat`/process ownership.
- **Dependencies:** `M17.1`.

---

### Milestone M17.3 — Container Runtime Validation & Staging Hardening (Phase 16.4 & 16.2 Closure)

- **Objective:** Close Phase 16.4 runtime validation (`Dockerfile.staging`, non-root UID `10001`, secret injection, worker health, ClamAV EICAR, Postgres/Redis persistence) and address Phase 16.3 remaining container hardening items.
- **Files and modules affected:**
  - `backend/Dockerfile.staging`, `docker-compose.staging.yml`, `backend/docker/*`, `deploy/staging.env.example`, `scripts/nginx/staging.prepared.conf`.
  - `backend/app/services/operational_alerts.py`, `backend/tests/test_operational_alerts.py`, `backend/tests/test_staging_container_config.py`.
- **Implementation requirements:**
  1. On a machine with Docker Engine + WSL2 running, build `backend/Dockerfile.staging` and run the Phase 16.4 runtime checklist (`id` == `10001:10001`, `/app/storage` persistence across container restart, redacted `docker compose config`, live worker health check across broker restart, ClamAV EICAR rejection + clean file pass).
  2. Harden `docker-compose.staging.yml`: pin official Postgres/Redis/Nginx/ClamAV image digests after pull, add `cap_drop` where compatible, and move Celery beat schedule file inside `/app/storage` or `/tmp` rather than read-only `/app`.
  3. Upgrade `operational_alerts.py` deduplication from process-local dict to Redis-backed TTL key (falling back to in-memory only in `development`/`test`).
- **Acceptance criteria:**
  - All Phase 16.4 runtime validation checks pass (`applyxai-staging-api` & worker healthy as non-root, ClamAV EICAR blocked, alerts deduped across workers).
  - `test_rendered_compose_config_hides_secret_values_and_internal_ports` passes under live `docker compose`.
- **Required tests:** `test_staging_container_config.py`, `test_operational_alerts.py`, `test_resume_malware_scan.py`, live Compose smoke + broker restart test.
- **Risks:** Requires Docker Desktop + WSL2 (absent on current workstation) and for hosted staging (Phase 16.2-R) requires owner server, DNS, TLS, and webhook URL.
- **Dependencies:** `M17.1`, `M17.2`, and external prerequisite: **Docker Engine / WSL2** (and **Phase 16.2-R owner action register** for hosted staging).

---

### Milestone M17.4 — Multi-Tenant Cutover, Edge Security & Execution/Discovery Hardening

- **Objective:** Complete technical readiness for multi-tenant enforcement (`TENANT_ENFORCEMENT`), database-level isolation, SSRF/rate-limit hardening, and prepare safe real-provider integration boundaries.
- **Files and modules affected:**
  - `backend/app/core/database.py`, `backend/app/services/tenant_context.py`, `backend/app/services/hostname_resolver.py`, `backend/app/api/admin.py` (login-as flow), `backend/app/api/admin_domains.py`, `backend/app/api/admin_job_sources.py`.
  - `backend/app/services/ai_service.py` (SSRF protection on admin AI `base_url` using `outbound_fetch` checks + usage/cost logging), `backend/app/services/destination_adapters.py`, `backend/app/services/job_discovery.py`.
  - `backend/alembic/versions/` (new additive migration for PostgreSQL RLS policies if approved; **never rewrite `0040`**).
  - `scripts/nginx/applyxai-edge.prepared.conf`, `scripts/nginx/applyxai-security-headers.conf`.
- **Implementation requirements:**
  1. Implement one-time host-bound `login-as` code redemption (`MULTI_TENANT_TARGET_ARCHITECTURE.md`) so super-admin impersonation never overwrites platform cookies on shared hosts.
  2. Implement PostgreSQL transaction-local `SET LOCAL app.institute_id` + connection pool reset verification (`test_tenant_enforcement.py` on PostgreSQL) and additive RLS policies on `institute_id`-scoped tables.
  3. Apply `outbound_fetch` SSRF/IP checks to admin-configured AI endpoints and webhook targets (`ALERT_WEBHOOK_URL`).
  4. Validate at least one non-fixture public RSS/Atom feed in staging with explicit operator terms sign-off; keep `linkedin.com`/`naukri.com` permanently blocked in server discovery/execution adapters unless explicit written provider authorization exists.
  5. Complete schema drift alignment audit in `test_migrations.py` beyond `user_profiles` (incremental additive migrations only).
- **Acceptance criteria:**
  - Cross-tenant and pool-reuse isolation tests pass on PostgreSQL with `TENANT_ENFORCEMENT=true` in test/staging.
  - One-time `login-as` rejects wrong hostname, replay, and expired codes.
  - All outbound HTTP helpers reject private/loopback/metadata IPs (except explicit `mock.applyxai.test` loopback test harness).
- **Required tests:** `test_tenant_enforcement.py`, `test_hostname_resolver.py`, `test_institute_domains.py`, `test_edge_infrastructure.py`, `test_discovery_hardening.py`, `test_destination_integration.py`, `test_migrations.py` on PostgreSQL.
- **Risks:** Enabling `TENANT_ENFORCEMENT` or wildcard Nginx before wildcard TLS DNS-01 verification breaks HSTS (`includeSubDomains`). Keep flags off until `PHASE6_EDGE_RUNBOOK.md` gate passes.
- **Dependencies:** `M17.2` (PostgreSQL test DB), `M17.3` (staging/TLS validation).

---

### Milestone M17.5 — Governance Closure & Monetization Phase 2 (Order-First Checkout) *(Gated)*

- **Objective:** Close Master Plan **Stage 1 / Wave 1** human approvals and implement **Stage 2 / Wave 3** (`MP-MON-05`–`10`) **only after explicit Form F and OD-01/OD-05 sign-off**.
- **Files and modules affected:**
  - Governance: `docs/monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md`, `OPEN_DECISIONS.md`, `OD_05_FEATURE_FLAG_DECISION_DRAFT.md`.
  - Backend (after Form F): `backend/app/models/monetization.py` (`orders`, `order_items`, `order_events`, `fulfilment_jobs`), `backend/app/services/order_service.py`, `backend/app/services/payments/`, `backend/app/api/orders.py`, `backend/app/api/staff.py`, `backend/alembic/versions/` (`0053+`).
  - Frontend (after Form F): `frontend/src/pages/admin/Staff.tsx`, `frontend/src/pages/admin/Catalogue.tsx`, `frontend/src/pages/app/Catalogue.tsx`, checkout/order status views.
- **Implementation requirements:**
  1. **Pre-code gate:** Obtain signed Forms A–E (`Phase 1 ACCEPT`), complete Staff grant UI gaps, and obtain signed Form F (`Phase 2 GO`) + `OD-01`/`OD-05` approval.
  2. Build server-side SKU/price-book resolution, transactional `orders` / `order_items` creation, idempotent payment provider checkout/webhook verification (sandbox/mock policy only), payment-uncertainty reconciliation (never blind retry), and generalized fulfilment job dispatch.
  3. Keep `ENABLE_MONETIZATION_CHECKOUT_V2=false` by default and preserve all legacy `/api/billing` and `/api/plans` paths unchanged when disabled.
- **Acceptance criteria:**
  - Draft/unpriced/unapproved SKUs cannot be purchased.
  - Decline, duplicate webhook, replay, timeout, uncertain state reconciliation, fulfilment retry, and permission-denied cases all pass automated tests.
  - Legacy billing tests remain 100% green with V2 flag off.
- **Required tests:** `test_monetization_phase1.py`, `test_billing_api.py`, `test_razorpay_util.py`, `test_gst_service.py`, new `test_orders_v2.py`, frontend `monetizationGuards.test.tsx`.
- **Risks:** Unauthorized production payment activation or breaking active legacy subscriptions. Enforce `ENABLE_MONETIZATION_CHECKOUT_V2=false` default and Form F pre-condition.
- **Dependencies:** `M17.1`, **Human Gate: Forms A–F + OD-01, OD-03, OD-05, OD-15**.

---

### Milestone M17.6 — AI Career Manager Workforce, Connect & CRM Unification (Master Plan Stages 5 & 7)

- **Objective:** Deliver Master Plan **MP-S5** (governed AI workforce registry & cost controls), **MP-WS-07** (ApplyX Connect / Mail Manager groundwork), and **MP-S7 / OD-18** (CRM deduplication & suppression).
- **Files and modules affected:**
  - `backend/app/services/ai_service.py`, `career_ai_service.py`, `mock_interview_service.py`, `admin_service.py`, new `ai_workforce` models/services/APIs, `notifications` / `institute_outreach` / `company_directory` services, `frontend/src/pages/admin/`, `frontend/src/pages/internal/`.
- **Implementation requirements:**
  1. Add structured AI usage/cost logging (token counts, latency, model, correlation ID, per-candidate/per-tenant quotas, retry/backoff) inside `ai_service.py`.
  2. Build governed AI worker registry (`worker_definitions`, `worker_executions`, scoped tool/permission bundles, prompt versioning, kill switch) preserving human Internal Agent accountability and candidate data isolation.
  3. Implement CRM lead/company deduplication and unified opt-out suppression propagation across email and WhatsApp (`OD-18`, `OD-23`).
  4. Scope Mail Manager OAuth (explicit read/draft/send consent, review-before-send) and ApplyX Connect channel timeline.
- **Acceptance criteria:**
  - AI workers cannot access unassigned candidates, self-approve, or exceed token/rate caps; human vs AI actions are clearly labelled in UI and audit trails.
  - Opt-out / suppression blocks outbound email and WhatsApp sends across all outreach tasks.
- **Required tests:** `test_ai_service.py`, `test_isolation.py`, `test_outreach_api.py`, `test_outreach_automation.py`, `test_email_isolation.py`, new workforce isolation & cost-cap tests.
- **Risks:** Prompt injection, silent cost runaway, or sending unconsented outreach.
- **Dependencies:** `M17.1`, `M17.2`, `OD-18` / `OD-19` / `OD-20` / `OD-23` decisions.

---

### Milestone M17.7 — Stabilization, Load/Security Verification & Enterprise Release Readiness (Stage 8)

- **Objective:** Satisfy Master Plan **Stage 8** and `AUDIT-DEEP-001`–`030` operational requirements before any production rollout or GA decision.
- **Files and modules affected:**
  - `scripts/backup_postgres.sh`, `scripts/verify_production_ops.sh`, `scripts/smoke_production.sh`, `.github/workflows/ci.yml`, `desktop/` signing config, new `tests/load/` (k6/Locust).
- **Implementation requirements:**
  1. Execute load/capacity tests (job search, AI queues, concurrent Playwright contexts, webhook bursts) and define SLOs, RPO, and RTO.
  2. Schedule automated encrypted `pg_dump` backups and execute a verified restore drill into an empty PostgreSQL instance.
  3. Complete OWASP / API penetration review, dependency advisory audit (`pip-audit` / `npm audit`), CSP cleanup, and Windows desktop Authenticode code-signing (`CSC_LINK`) + `latest.yml` auto-update verification.
  4. Resolve Android scope (`AUDIT-DEEP-006`) via formal Product decision (separate greenfield project vs descoped from Web+Desktop GA).
  5. Remediate production ops checklist (`Wave 0` of `16_FINAL_IMPLEMENTATION_ROADMAP.md`: `APP_ENV=production`, `PAYMENT_PROVIDER=razorpay`, `/api/docs` 404, Alembic upgrade to head after snapshot) **only when explicitly authorized by owner**.
- **Acceptance criteria:**
  - Signed Stage 8 production-readiness review across Engineering, Security, Finance, Product, and Operations; zero unaccepted P1/CRITICAL findings.
- **Required tests:** Full CI matrix (`backend` + Postgres, `engine`, `frontend` + Playwright E2E), load suite, automated backup/restore verification, `verify_production_ops.sh`.
- **Risks:** Deploying before Wave 0 production-config remediation or backup proof risks data loss and unauthenticated/free-checkout exposure.
- **Dependencies:** `M17.1`–`M17.6`, plus explicit owner authorization for any staging/production host work.

---

## 5. Recommended first development milestone

Start immediately with **Milestone M17.1 — Workspace Hygiene, Test Reliability & Source-Control Baseline**:

1. It requires **no external infrastructure** (no Docker, no staging server, no `TEST_POSTGRES_URL`, no signed Form F).
2. It clears the **320-path dirty working tree** risk before new Phase 17 code lands on top of Phases 1–16.4.
3. It resolves the **3 active test-suite failures/leaks** discovered in Phase 17.0 (`test_auth_api.py` `httpx 0.29.0` cookie domain issue, `test_playwright_runtime.py` asyncio loop leak, and `test_staging_container_config.py` `FileNotFoundError` when `docker` is absent), giving a trustworthy 100% green CI/local baseline for all subsequent milestones.
