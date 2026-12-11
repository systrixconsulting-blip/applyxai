# Master plan implementation backlog

**Source:** [`MASTER_PLAN_TRACEABILITY.md`](./MASTER_PLAN_TRACEABILITY.md) · **Waves:** [`MASTER_PROJECT_PLAN.md`](./MASTER_PROJECT_PLAN.md) §11 + plan Wave 0–4  
**Repo:** `socialapp` (Phase 17.1 closure `5952f72`, Alembic `0052`) · Phase 2 **BLOCKED** until Form F

---

## Wave 0 — Governance & repository baseline (now)

| ID | Action | Owner | Status |
|----|--------|-------|--------|
| W0-01 | Classify dirty paths (400 expanded / 326 collapsed pre-closure); protect unrelated work | Engineering | **Done** (2026-12-03) — `D:\backups\applyxainew\phase17_1_pre_remediation_20261203` (320/320) + checkpoint (327/327); reconciled in local commits `c6497d6`, `2b78eda`, `2ec9c9e` ([`audit/PHASE17_1_FINAL_GIT_CLOSURE.md`](./audit/PHASE17_1_FINAL_GIT_CLOSURE.md)) |
| W0-02 | Track `docs/` + monetization in git (no destructive git ops) | Engineering | **Done** (2026-12-03) — Option B1 completed (12 restored, 15 archived under `docs/archive/`, 20 superseded deletions accepted, 22 scratch items removed) |
| W0-03 | Add master plan + traceability to authoritative index | Done | [`docs/README.md`](./README.md) |
| W0-04 | Complete Form E in approval packet | Engineering | **Done** (2026-12-03) — Wave A + Wave B+C committed locally; no remote push |
| W0-05 | Provision `TEST_POSTGRES_URL` disposable DB; run migration matrix | Engineering / Owner | **BLOCKED (Host BIOS VT-x + WSL2)** — `docker-compose.dev.yml`, `postgres_safety.py` (13/13), and `backend/docker/dev-postgres-init.sh` ready; live PG `5435` startup awaiting Intel VT-x BIOS enable + `wsl --update` + `D:\Docker\data` ([`audit/PHASE17_2_POSTGRES_VALIDATION.md`](./audit/PHASE17_2_POSTGRES_VALIDATION.md)) |
| W0-06 | LoginPage vitest: fix a11y label or waive with exception | Engineering | **Done** (2026-11-07; re-verified 166/166 Vitest pass 2026-12-03) |
| W0-07 | Document SQLite 0040 chain failure disposition (no migration rewrite) | Engineering | Done in gate docs (verified in `test_migrations.py`) |
| W0-08 | Phase 17.1 & 17.2 test/runtime validation (Chromium on `D:\Playwright\applyxainew`, Redis/Celery isolation, E2E) | Engineering | **Done (Local Non-Docker)** (2026-12-03) — `backend/tests` 771 passed / 2 PG-blocked skipped (0 Chromium skips; `test_playwright_runtime.py` 15/15); `tests` 394 passed / 1 skipped; `frontend` Vitest 166 + E2E 2 + typecheck 0; `desktop` tsc 0; Compose static 18/18 ([`audit/PHASE17_2_FINAL_CLOSURE.md`](./audit/PHASE17_2_FINAL_CLOSURE.md)) |

Handoff: [`WAVE0_GOVERNANCE_HANDOFF.md`](./WAVE0_GOVERNANCE_HANDOFF.md)

---

## Wave 1 — Phase 1 acceptance & gate closure

| ID | Action | Owner | Status |
|----|--------|-------|--------|
| W1-01 | Form A — Engineering/Sponsor/Product accept Ph1 | Human | BLOCKED |
| W1-02 | Form B — OD-05 Engineering sign | Human | BLOCKED |
| W1-03 | Form C — Rollout plan quad sign | Human | BLOCKED |
| W1-04 | Form D — Non-prod provider policy | Human | BLOCKED |
| W1-05 | Staff revoke-on-next-request test | Engineering | **Done** (`test_suspended_staff_*`, `test_revoked_assignment_*`) |
| W1-06 | Route-level vitest for catalogue/internal (optional) | Engineering | **Done** (`monetizationGuards.test.tsx`) |

Unlocks: Phase 2 *authorization* (not coding until Form F).

---

## Wave 2 — Master plan items outside Phase 2 monetization

Execute by **MP-ID** priority from traceability (Product/Sponsor to rank).

| Theme | Example MP-IDs | Status |
|-------|----------------|--------|
| CRM / outreach hardening | MP-WS-09, MP-S7 | PARTIAL — extend tests |
| Job intelligence | MP-WS-04, §7.2 | **PARTIAL → 1.3.0** — tiered interval discovery + Telegram channel JobSources (flags OFF); see [`planning/V1_3_0_TELEGRAM_INTERVAL_DISCOVERY.md`](./planning/V1_3_0_TELEGRAM_INTERVAL_DISCOVERY.md) |
| AI workforce foundation | MP-S5, MP-CH-06 | **PARTIAL** — MVP mock + gated LIVE provider JSON; account/application/mail still FUNCTIONAL_MOCK |
| ApplyX Connect | §7.5 | **MVP code** (2026-12-06) — `ENABLE_APPLYX_CONNECT` default OFF; `/api/connect/*` |
| Staff admin UI | MP-PORT-05 | **Done** (grant/list/revoke + confirms) |

**Rule:** No Wave 2 item may enable production payments or Phase 2 orders without Form F.

---

## Wave 3 — Monetization Phase 2 (BLOCKED)

| ID | Scope | Status |
|----|-------|--------|
| W3-ALL | MP-S2, MP-MON-05–10, checkout UI | **Code ready, flag OFF** — `/api/orders/checkout` + Alembic 0072; Form F still required to enable |

Design: [`monetization/PHASE_2_PRE_IMPLEMENTATION_DESIGN.md`](./monetization/PHASE_2_PRE_IMPLEMENTATION_DESIGN.md)

---

## Wave 4 — Phase 3+ finance & CRM merge

| ID | Scope | Status |
|----|-------|--------|
| W4-01 | Ledger, refunds, payouts (MP-S3) | **PARTIAL** — ledger MVP + auto-post capture/refund; RazorpayX auto-payouts TBD (needs API keys) |
| W4-02 | OD-18 CRM unification | **PARTIAL (narrow)** — shared email+WhatsApp suppression **DONE**; staged lead↔company map scaffold **DONE** (propose/confirm/rollback, no blind merge). Owner survivorship field policy text still open. |
| W4-03 | Employer contracts (MP-MON-12) | **CLOSED — OUT OF SCOPE** (2026-12-08 owner decision — no direct employer-contract business model; see [`monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`](./monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md)) |
| W4-04 | Discounts / promotions (MP-MON-03) | **CLOSED — OUT OF SCOPE** (2026-12-08 owner decision — no coupons/promo engines; fixed catalogue pricing; see [`monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md`](./monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md)) |

Separate business GO per master plan §11.

---

## Quick reference — must not start until approved

- Production enable of `orders` / `/api/orders/checkout` → **Wave 3 / Form F** (code exists flag-off; see [`audit/COMPLETE_EVERYTHING_CLOSURE.md`](./audit/COMPLETE_EVERYTHING_CLOSURE.md))
- Production payment providers → **OD-01 + MP-S3**
- `ENABLE_MONETIZATION_*` in prod → **OD-05 / Form F signed**
- Historical migration 0040 rewrite → **explicit Engineering exception only**
- Forms A–F templates → [`governance/FORMS_A_F_TEMPLATES.md`](./governance/FORMS_A_F_TEMPLATES.md)

---

## Product gap audit — closure notes (2026-12-04)

Source: Cursor plan `full_product_gap_audit`. Alembic head is now **0067**; backend has ~113 test files.

| Area | Status | Notes |
|------|--------|-------|
| Reported bugs (admin companies import, pipeline stages, agent source link) | **Done** | Covered by `Admin.test.tsx` and `test_job_brief.py` |
| Simulated apply | **Done (labelled)** | `execution.run_mock` results are labelled "simulated" in the UI and API; they never count as submitted |
| Scheduled brief search | **Done** | Celery beat `scheduled-brief-searches` every 15 min; per-brief interval `BRIEF_SEARCH_INTERVAL_HOURS` (24 default, 0 disables), `BRIEF_SEARCH_MAX_PER_TICK`, `BRIEF_SEARCH_MAX_FAILURES`, `BRIEF_SEARCH_RETRY_MINUTES`, `BRIEF_AUTO_SEARCH_ON_VERIFY` |
| Failure alerts | **Done** | Failed searches and failed/uncertain executions notify the assigned agent (and the candidate for executions); agents get the notification bell |
| Real submission, email path | **Done** | Mail-apply sends from the candidate's own Gmail only (never the platform address) with a job and resume picker |
| Real submission, ATS adapters (Greenhouse, Lever, Ashby) + LinkedIn/Naukri/Facebook server apply | **Done (local/dev defaults ON)** | `DESTINATION_INTEGRATIONS_ENABLED` + `PLAYWRIGHT_RUNTIME_ENABLED` default true; LI/Naukri hard-blocks removed; playbooks + Easy Apply / Naukri / FB engines; approve via `scripts/approve_live_ats_destinations.py`. Captcha/OTP still pause honestly. |
| Job marketplace search + candidate dismiss | **Done** | `GET /api/jobs/search`, dismiss/restore on for-you; discovery default ON |
| Learned job ranker (`learned-1`) | **Done** | Dataset + train script + embedding cache tables + blend into match refresh / brief search |
| Auto signup LinkedIn/Facebook/aggregators | **Done** | `ASSISTED_ONLY_SIGNUP` emptied; dedicated LI/FB playbooks |
| Admin: job remove/restore/export, company edit/merge/export, refunds, entitlements | **Done** | `admin_ops_service`, `/admin/*` routes, audited; refunds call Razorpay and update `payments.refunded_cents` |
| Institute: billing (payments + GST invoices) | **Done** | `/institute/payments`, `/institute/invoices`, `/institute/billing` page |
| Institute: suspend email | **Done** | Suspend now sends a "paused" mail, not the "released" mail |
| Partner: error states, KYC/commission/payout notifications | **Done** | Pages show the error; `partner_service` notifies on KYC verified/rejected, commission approved, payout approved/paid/rejected |
| Still open | Pending | Forms A–F sign-off; Form F checkout enable; live external actions hardening; inbound email IMAP; OD-18 narrow items (map policy / shared opt-out); live PG migration matrix (W0-05). *(MP-MON-12 + MP-MON-03: CLOSED — OUT OF SCOPE. Candidate nav/Vault Vitest/partner marketing honesty/workforce MOCK UX closed 2026-12-08.)* |

### Institute outreach removed (2026-12-05)

Campus-side Outreach (`/institute/outreach`, `/api/institute/outreach/*`) was removed on purpose: the institute panel has no outreach functions. Outreach is now an admin-only tool. The `owner_institute_id` columns on `institute_scrape_jobs` and `institute_leads` are kept (no migration, data intact) but nothing reads or sets them.

Admin Outreach (2026-12-08): email **outbound** chat channel + per-lead hold schedule are built; inbound email IMAP sync still needs a mail host. Scrape cancel / lead delete / CSV / confirms / intervals already done earlier.


### Admin gaps completion (2026-12-05)

Buildable Admin gaps from the completion plan are **Done**:
- Outreach: Send/Convert confirms, scrape cancel, lead delete (non-converted), send-interval fields, leads/sends CSV export, replied/converted rates on Leads stats
- Partner money confirms (commission approve/void, payout approve/reject/pay)
- Job sources: credential set/revoke, health panel, runs drawer
- Domains: DNS check, certificate issue/review, edge wildcard plan + install-check (truthful ACME issued: false)
- Monitors: paginated preparation recent rows and execution request table
- Staff admin UI is complete in code (stale API-only notes are historical)

Still deferred (external API or human only): inbound email IMAP, Form F checkout enable, live AI credits, live external apply/signup flags, Forms A–F, W0-05 Docker PG host, RazorpayX auto-payouts, ACME live certs. OD-18 remains **narrow PARTIAL** (mapping policy + shared opt-out — not a new CRM).

**Scope correction (2026-12-08):**  
- **MP-MON-12** Employer Contract Management — **CLOSED — OUT OF SCOPE**.  
- **MP-MON-03** Discounts / Promotions — **CLOSED — OUT OF SCOPE** (no coupons, promo campaigns, discount engines).  
Fixed catalogue pricing, GST, checkout, ledger, partner commissions, AI workforce, job discovery/applications, and candidate/institute/partner commerce remain in scope.
