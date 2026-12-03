# ApplyX AI documentation index

## Site runtime audit

| Doc | Description |
|-----|-------------|
| [`SITE_AUDIT_COMPARE.md`](./SITE_AUDIT_COMPARE.md) | Local vs production public site / API smoke comparison |
| [**Deep enterprise audit**](./audit/deep_enterprise_audit/00_MASTER_DEEP_AUDIT.md) | Full read-only audit (2026-12-01): ops, RBAC, monetization, desktop, security, tests — **NO-GO** verdict |
| [`MULTI_TENANT_EXISTING_SYSTEM_AUDIT.md`](./MULTI_TENANT_EXISTING_SYSTEM_AUDIT.md) | Phase 0 institute tenancy and domain-management audit (no implementation) |
| [`MULTI_TENANT_TARGET_ARCHITECTURE.md`](./MULTI_TENANT_TARGET_ARCHITECTURE.md) | Phase 1 architecture with Phase 1.1 decisions closed (not accepted, not implemented) |

---

## Master program plan (authoritative)

| Doc | Description |
|-----|-------------|
| [`MASTER_PROJECT_PLAN.md`](./MASTER_PROJECT_PLAN.md) | v1.0 text extract from Word master plan |
| [`ApplyX_AI_Master_Project_Plan_v1.docx`](./ApplyX_AI_Master_Project_Plan_v1.docx) | Original Word source (binary) |
| [**`MASTER_PLAN_TRACEABILITY.md`**](./MASTER_PLAN_TRACEABILITY.md) | **Completed vs backlog matrix (MP-IDs)** |
| [`BACKLOG.md`](./BACKLOG.md) | Waves 0–4 execution order |
| [`WAVE0_GOVERNANCE_HANDOFF.md`](./WAVE0_GOVERNANCE_HANDOFF.md) | Git/test strategy (Wave 0) |
| [`COMMIT_SLICES.md`](./COMMIT_SLICES.md) | Suggested `git add` slices A–D |

**Phase status:** Phase 1 implementation in tree — **formal acceptance pending**. Phase 2 monetization — **NO-GO** (see monetization gate docs).

---

## Monetization phase gates

| Doc | Description |
|-----|-------------|
| [`monetization/README.md`](./monetization/README.md) | Monetization index |
| [`monetization/PHASE_2_GATE_CLOSURE_REVIEW.md`](./monetization/PHASE_2_GATE_CLOSURE_REVIEW.md) | Current NO-GO verdict |
| [`monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md`](./monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md) | Blank sign-off forms |
| [`monetization/PHASE_1_CLOSEOUT.md`](./monetization/PHASE_1_CLOSEOUT.md) | Phase 1 evidence |
| [`monetization/OPEN_DECISIONS.md`](./monetization/OPEN_DECISIONS.md) | OD-01–23 |

Earlier Phase 0 reports may exist in git history; monetization operational docs live under `docs/monetization/`.

---

## Development, operations & historical archive

| Doc | Description |
|-----|-------------|
| [`DEVELOPMENT.md`](./DEVELOPMENT.md) | Local development setup (backend, frontend, Celery, billing, tests) |
| [`BILLING.md`](./BILLING.md) | Production billing scope (Razorpay / Stripe / dev null provider) |
| [`PRODUCTION_OPS.md`](./PRODUCTION_OPS.md) | Host operations checklist (`verify_production_ops.sh` / `update_server.sh`) |
| [`EMAIL.md`](./EMAIL.md) | Hostinger SMTP configuration and troubleshooting |
| [`PARTNER_PAYOUT.md`](./PARTNER_PAYOUT.md) | Partner KYC and RazorpayX payout workflow |
| [`RELEASE_VERSION.md`](./RELEASE_VERSION.md) & [`INSTALLER.md`](./INSTALLER.md) | Versioning (`VERSION`) and Windows installer instructions |
| [`legal.md`](./legal.md) & [`contributor-consent/contributors.md`](./contributor-consent/contributors.md) | Legal disclaimer and Aug 2026 AGPL-3.0 -> MIT provenance |
| [`archive/README.md`](./archive/README.md) | Historical audits, legacy CLI configuration guides, and deletion index |
| [`audit/PHASE17_1_FINAL_GIT_CLOSURE.md`](./audit/PHASE17_1_FINAL_GIT_CLOSURE.md) | Phase 17.1 Option B1 documentation reconciliation & local Git closure |
| [`audit/PHASE17_2_FINAL_CLOSURE.md`](./audit/PHASE17_2_FINAL_CLOSURE.md) | Phase 17.2 infrastructure parity, Playwright/E2E, and regression closure |
| [`planning/PHASE17_3_EXECUTION_PLAN.md`](./planning/PHASE17_3_EXECUTION_PLAN.md) | Phase 17.3 container runtime validation & staging hardening plan (planning only) |
