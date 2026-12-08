# Master plan traceability matrix

**Baseline:** [`MASTER_PROJECT_PLAN.md`](./MASTER_PROJECT_PLAN.md) (v1.0, extracted 2026-11-07)
**Repository:** `socialapp` @ `5952f72` (Phase 17.1 closure; Phase 17.2 validated locally) · Alembic **0052**
**Legend:** `COMPLETE` | `PARTIAL` | `NOT_STARTED` | `BLOCKED` | `N/A`

Monetization gates: [`monetization/PHASE_2_GATE_CLOSURE_REVIEW.md`](./monetization/PHASE_2_GATE_CLOSURE_REVIEW.md) · Decisions: [`monetization/OPEN_DECISIONS.md`](./monetization/OPEN_DECISIONS.md)

---

## A. Program roadmap stages (Master plan §11)

| MP-ID | Stage | Status | Repo / doc evidence | Tests | Depends | Next action |
|-------|-------|--------|---------------------|-------|---------|-------------|
| MP-S0 | Stage 0 — governance & repo baseline | **COMPLETE** | Backups 320/320 & 327/327 verified; Option B1 docs reconciled; 22 scratch cleaned; local commits `c6497d6`, `2b78eda`, `2ec9c9e`, `5952f72` ([`audit/PHASE17_1_FINAL_GIT_CLOSURE.md`](./audit/PHASE17_1_FINAL_GIT_CLOSURE.md)) | Backend 771 pass / 2 PG-blocked skip; engine 394 pass / 1 skip; Vitest 166 + E2E 2 pass | — | Owner VT-x/WSL2 action for live Docker parity |
| MP-S1 | Stage 1 — Monetization Ph1 acceptance | **PARTIAL** | Ph1 in tree; acceptance **pending** | Backend 771 pass (incl. `test_monetization_phase1`) | Form A | Human approval packet |
| MP-S2 | Stage 2 — Monetization Ph2 checkout | **BLOCKED** | No `orders` domain | — | Form F, gates 1–9 | NO-GO |
| MP-S3 | Stage 3 — Financial integrity / prod $ | **NOT_STARTED** | No ledger/refund engine | — | MP-S2, OD-12 | Later GO |
| MP-S4 | Stage 4 — Career platform foundation | **PARTIAL** | Candidate app, jobs, applications, profile, domain challenge tiebreaker fixed | Many `test_*` pass (incl. `test_admin_domains` 35/35) | MP-S1 optional | Per MP §7 backlog |
| MP-S5 | Stage 5 — AI Career Manager / workforce | **NOT_STARTED** | AI services exist; no worker registry | Partial AI tests | Governance §6 | Design |
| MP-S6 | Stage 6 — Application/interview/learning | **PARTIAL** | Resumes, mock/live interview, automation, Chromium `1255`/`1248` cached on `D:\Playwright\applyxainew` | `test_playwright_runtime` **15/15 pass (0 skips)**; E2E 2/2 pass | — | Staging container runtime check (M17.3) |
| MP-S7 | Stage 7 — Growth / CRM / revenue ops | **PARTIAL** | Institute outreach, partner, referrals | `test_institute_partner` | OD-18 | CRM unify open |
| MP-S8 | Stage 8 — Stabilization / GA | **PARTIAL** | Compose `dev` + `staging` configs pass (18/18); Redis/PG isolation guards in tree; live Docker Engine blocked by BIOS VT-x + WSL2 kernel | Backend 771 pass / 2 PG skip; Compose 18/18; E2E 2/2 | All prior | BIOS VT-x + `wsl --update` → live PG/Redis → M17.3 ([`planning/PHASE17_3_EXECUTION_PLAN.md`](./planning/PHASE17_3_EXECUTION_PLAN.md)) |

---

## B. Monetization capabilities (Master plan §8.2)

| MP-ID | Requirement | Status | Evidence | Tests | Depends | Next action |
|-------|-------------|--------|----------|-------|---------|-------------|
| MP-MON-01 | Product catalogue / SKU / versions | **PARTIAL** | `monetization.py`, mig 0041, admin UI | `test_monetization_phase1` | OD-03 | Formal accept Ph1 |
| MP-MON-02 | Price books / approve / publish | **PARTIAL** | `pricing_*_service`, admin APIs | approve/publish test | OD-03,04 | Finance sign-off |
| MP-MON-03 | Discounts / promotions | **NOT_STARTED** | — | — | OD-03 | Policy + schema |
| MP-MON-04 | Entitlements / feature limits | **PARTIAL** | `entitlements`, `entitlement_service` | grant test | OD-04 | Plan bridge |
| MP-MON-05 | Generic orders / order_items | **BLOCKED** | — | — | Phase 2 GO | MP-S2 |
| MP-MON-06 | Checkout + provider adapters | **PARTIAL** | Legacy `billing_service`, Razorpay/Stripe/null | `test_billing_api` | OD-01,05 | V2 blocked |
| MP-MON-07 | Webhooks / idempotency | **PARTIAL** | `BillingEvent`, billing confirm | billing tests | — | Extend for orders |
| MP-MON-08 | Subscriptions / renewals | **PARTIAL** | `subscriptions`, Celery patterns | billing tests | MP-MON-05 | Coexistence design |
| MP-MON-09 | Invoices / tax snapshots | **PARTIAL** | `gst_service`, `tax_invoices` | GST 10 pass | OD-15 | Order snapshot TBD |
| MP-MON-10 | Fulfilment jobs / events | **PARTIAL** | `live_interview_orders` only | `test_live_interview` | MP-MON-05 | Generalize registry |
| MP-MON-11 | Usage metering | **PARTIAL** | `usage_service`, `usage_counters` | resume limits test | — | Event idempotency TBD |
| MP-MON-12 | Institution / employer contracts | **NOT_STARTED** | Institute billing partial | institute tests | Ph4 scope | — |
| MP-MON-13 | Partner commission | **PARTIAL** | `partner_*` models/services | institute_partner 22 | OD-13,14 | Payout policy |
| MP-MON-14 | Double-entry ledger | **NOT_STARTED** | — | — | MP-S3 | Explicit GO |

---

## C. Workstreams (Master plan §12)

| MP-ID | Workstream | Status | Evidence | Tests | Next action |
|-------|------------|--------|----------|-------|-------------|
| MP-WS-01 | Product & UX | **PARTIAL** | React app, multiple portals | typecheck 0; Vitest 166 pass | Master UX backlog |
| MP-WS-02 | Platform Engineering | **PARTIAL** | FastAPI, Alembic 0052 (SQLite dev), Celery | Backend 745 pass / 7 env-skip | PG migration test (M17.2) |
| MP-WS-03 | Candidate Operations | **PARTIAL** | `/app/*`, support, dashboard | isolation tests | Staff grant UI |
| MP-WS-04 | Job Intelligence | **PARTIAL** | `jobs`, automation, scrape outreach | automation tests | Verification states |
| MP-WS-05 | AI Workforce | **PARTIAL** | `*_ai_service`, mock interview AI | ai_service tests | Registry §6 |
| MP-WS-06 | Application & Career | **PARTIAL** | `applications`, resumes, agent | applications tests | Reconciliation |
| MP-WS-07 | Connect & Notifications | **PARTIAL** | notifications, WhatsApp outreach | notification tests | ApplyX Connect |
| MP-WS-08 | Learning & Assessment | **PARTIAL** | mock interviews, courses N/A | mock interview tests | Course catalogue |
| MP-WS-09 | CRM & Growth | **PARTIAL** | institute leads, outreach, partner | outreach tests | OD-18 merge |
| MP-WS-10 | Monetization | **PARTIAL** | See §B | monetization + billing | Close MP-S1 |
| MP-WS-11 | Finance & Compliance | **NOT_STARTED** | GST only | gst tests | MP-S3 |
| MP-WS-12 | Security & Reliability | **PARTIAL** | RBAC, 2FA, audit_actions, refresh reuse isolation verified (`httpx2` jar fix) | `test_auth_api` 29/29 pass; security tests pass | Pen test Stage 8 |

---

## D. Portal & route model (Master plan §3.3, §4)

| MP-ID | Portal / API | Status | Evidence | Tests |
|-------|--------------|--------|----------|-------|
| MP-PORT-01 | Candidate `/app` | **COMPLETE** | `App.tsx` routes | many |
| MP-PORT-02 | Super Admin `/admin` | **COMPLETE** | admin APIs + UI | admin tests |
| MP-PORT-03 | Institute `/institute` | **COMPLETE** | institute router | institute_partner |
| MP-PORT-04 | Partner `/partner` | **COMPLETE** | partner router | institute_partner |
| MP-PORT-05 | Internal Agent `/internal` | **PARTIAL** | shell + staff APIs | monetization staff tests |
| MP-PORT-06 | Employer portal | **N/A** | Excluded by plan | — |
| MP-PORT-07 | Human staff APIs `/api/staff/*` | **PARTIAL** | `staff.py`, `admin_staff.py` | staff tests |
| MP-PORT-08 | Machine `/api/internal/*` | **COMPLETE** | `internal_outreach` etc. | — |

---

## E. Domain entity inventory (Appendix B — summary)

| Domain group | Planned entities (subset) | Status | Existing tables (sample) |
|--------------|----------------------------|--------|-------------------------|
| Identity / staff | staff_members, assignments | **PARTIAL** | + users, institute_members |
| Candidate | profiles, preferences, consent_records | **PARTIAL** | user_profiles, applications, resumes |
| Job intelligence | jobs, companies, verification | **PARTIAL** | jobs, company_directory_profiles |
| Matching / application | applications, submission_events | **PARTIAL** | applications, automation_logs |
| Communication | messages, channels | **PARTIAL** | notifications, outreach messages |
| AI workforce | worker_definitions, executions | **NOT_STARTED** | — (services only) |
| Learning / interview | sessions, assessments | **PARTIAL** | mock_interview_*, live_interview_* |
| CRM / growth | leads, campaigns | **PARTIAL** | institute_leads, partner_campaigns |
| Monetization | products…entitlements | **PARTIAL** | migration 0041 tables |
| Monetization | orders, order_items, fulfilment_jobs | **BLOCKED** | live_interview_orders only |
| Finance | journal_*, refunds, payouts | **NOT_STARTED** | payments, tax_invoices partial |

Full entity list: Master plan Appendix B; do not create all tables without approved phase.

---

## F. Chapter-level program areas (§1–§22)

| MP-ID | Chapter | Status | Notes |
|-------|---------|--------|-------|
| MP-CH-01 | Executive summary | **N/A** | Governance |
| MP-CH-02 | Vision / objectives | **N/A** | OKR TBD |
| MP-CH-03 | Scope / boundaries | **PARTIAL** | Employer portal N/A honored |
| MP-CH-04 | Roles / portals | **PARTIAL** | Staff RBAC sign-off open |
| MP-CH-05 | Operating model (43 depts) | **NOT_STARTED** | Target org |
| MP-CH-06 | AI workforce | **NOT_STARTED** | |
| MP-CH-07 | Core workflows | **PARTIAL** | Candidate/automation strong |
| MP-CH-08 | Monetization plan | **PARTIAL** | §B |
| MP-CH-09 | Technical architecture | **PARTIAL** | Monolith verified |
| MP-CH-10 | Privacy / security | **PARTIAL** | Policies partial |
| MP-CH-11 | Roadmap | **PARTIAL** | §A |
| MP-CH-12 | Workstreams | **PARTIAL** | §C |
| MP-CH-13 | Governance RACI | **NOT_STARTED** | Owners UNASSIGNED |
| MP-CH-14 | Current repo status | **COMPLETE** | Matches gate closure docs |
| MP-CH-15 | Decision register | **PARTIAL** | OPEN_DECISIONS |
| MP-CH-16 | QA framework | **PARTIAL** | See regression report |
| MP-CH-17 | Risk register | **NOT_STARTED** | In master doc |
| MP-CH-18 | Ops readiness | **NOT_STARTED** | |
| MP-CH-19 | Reporting cadence | **NOT_STARTED** | |
| MP-CH-20 | 30-day actions | **PARTIAL** | BACKLOG waves |
| MP-CH-21 | Cursor rules | **N/A** | |
| MP-CH-22 | Definition of done | **NOT_STARTED** | |

---

## G. Monetization phase map (repo program ↔ master plan)

| Repo phase | Master plan stage | Matrix |
|------------|-------------------|--------|
| Phase 0 discovery | Pre-S1 | Docs partial on disk |
| Phase 1 catalogue | MP-S1 / MP-MON-01–04 | PARTIAL accept |
| Phase 2 orders/checkout | MP-S2 / MP-MON-05–10 | BLOCKED |
| Phase 3 finance | MP-S3 / MP-MON-14 | NOT_STARTED |
| Phase 4 institution/employer | MP-S7 slice | NOT_STARTED |

Detail: [`monetization/PHASE_1_CLOSEOUT.md`](./monetization/PHASE_1_CLOSEOUT.md) §3A.

---

## H. BACKLOG pointer

Prioritized waves and owners: [`BACKLOG.md`](./BACKLOG.md).

**Counts (this matrix):** COMPLETE 4 · PARTIAL 38 · NOT_STARTED 14 · BLOCKED 4 · N/A 3 (approx.; rows are planning-level, not every bullet in Word).

---

## Addendum — product gap audit (2026-12-04)

Alembic is now **0067** (`payment_refunds`). Evidence for the audit closure lives in [`BACKLOG.md`](./BACKLOG.md) ("Product gap audit — closure notes").

| MP-ID | Status | Evidence | Tests |
|-------|--------|----------|-------|
| MP-S3 (refunds) | **PARTIAL** | Admin refund of a captured payment (Razorpay `refund_payment`, audited, reduces revenue); no ledger or payout reconciliation | `test_admin_ops.py` |
| MP-PORT (institute) | **PARTIAL** | Billing page, payments and GST invoice PDFs scoped to the campus | `test_institute_billing.py`, `Billing.test.tsx` |
| MP-PORT (partner) | **PARTIAL** | KYC / commission / payout notifications; error states | `test_institute_partner.py`, `Billing.test.tsx` |
| MP-PORT (staff) | **PARTIAL** | Scheduled searches, failure alerts, mail-apply pickers, portal credential hand-off | `test_job_brief.py`, `test_application_execution.py`, `test_staff_portals.py`, `test_mailbox.py`, `Mailbox.test.tsx` |
| Automated ATS submission | **NOT_STARTED (by decision)** | Only the simulated runner and email-apply exist; adapters need an agreed scope | — |


## Addendum — Admin gaps completion (2026-12-05)

Admin operator polish shipped: outreach cancel/delete/export/stats/intervals + confirms; job-source credential/health/runs UI; domains DNS/cert/edge operator UI; preparation and execution monitor row tables. Deferred items remain Form F, ledger, ATS adapters, email chat.
