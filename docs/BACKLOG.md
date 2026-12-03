# Master plan implementation backlog

**Source:** [`MASTER_PLAN_TRACEABILITY.md`](./MASTER_PLAN_TRACEABILITY.md) · **Waves:** [`MASTER_PROJECT_PLAN.md`](./MASTER_PROJECT_PLAN.md) §11 + plan Wave 0–4  
**Repo:** `d2f6d08` · Phase 2 **BLOCKED** until Form F

---

## Wave 0 — Governance & repository baseline (now)

| ID | Action | Owner | Status |
|----|--------|-------|--------|
| W0-01 | Classify dirty paths (105 on 2026-11-07; 389 expanded / 321 collapsed pre-M17.1); protect unrelated work | Engineering | **IN_REVIEW** — backed up & verified on `D:\backups\applyxainew\phase17_1_pre_remediation_20261203`; slices in [`planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md`](./planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md) (owner commit approval pending) |
| W0-02 | Track `docs/` + monetization in git (no destructive git ops) | Engineering | **IN_REVIEW** — 47 deletions audited in [`audit/PHASE17_1_GIT_RECONCILIATION.md`](./audit/PHASE17_1_GIT_RECONCILIATION.md); awaiting owner approval |
| W0-03 | Add master plan + traceability to authoritative index | Done | [`docs/README.md`](./README.md) |
| W0-04 | Complete Form E in approval packet | Engineering | **Guide:** [`COMMIT_SLICES.md`](./COMMIT_SLICES.md) · [`planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md`](./planning/PHASE17_1_COMMIT_APPROVAL_PACKET.md) |
| W0-05 | Provision `TEST_POSTGRES_URL` disposable DB; run migration matrix | Engineering | OPEN (blocked locally; M17.2) |
| W0-06 | LoginPage vitest: fix a11y label or waive with exception | Engineering | **Done** (2026-11-07; re-verified 166/166 Vitest pass 2026-12-03) |
| W0-07 | Document SQLite 0040 chain failure disposition (no migration rewrite) | Engineering | Done in gate docs (verified in `test_migrations.py`) |
| W0-08 | Phase 17.1 test reliability remediation (refresh cookie jar, Playwright loop/UTF-8 cleanup, Docker CLI guard, domain challenge tiebreaker) | Engineering | **Done** (2026-12-03) — `backend/tests` 745 passed / 7 env-gated skipped; `tests` 394 passed / 1 skipped; `frontend` 166 passed + typecheck 0; `desktop` tsc 0 ([`audit/PHASE17_1_WORKSPACE_AND_TEST_RELIABILITY.md`](./audit/PHASE17_1_WORKSPACE_AND_TEST_RELIABILITY.md)) |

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
| Job intelligence | MP-WS-04, §7.2 | PARTIAL |
| AI workforce foundation | MP-S5, MP-CH-06 | NOT_STARTED |
| ApplyX Connect | §7.5 | NOT_STARTED |
| Staff admin UI | MP-PORT-05 | PARTIAL — API only |

**Rule:** No Wave 2 item may enable production payments or Phase 2 orders without Form F.

---

## Wave 3 — Monetization Phase 2 (BLOCKED)

| ID | Scope | Status |
|----|-------|--------|
| W3-ALL | MP-S2, MP-MON-05–10, checkout UI | **BLOCKED** — Form F + all gates PASS |

Design: [`monetization/PHASE_2_PRE_IMPLEMENTATION_DESIGN.md`](./monetization/PHASE_2_PRE_IMPLEMENTATION_DESIGN.md)

---

## Wave 4 — Phase 3+ finance & CRM merge

| ID | Scope | Status |
|----|-------|--------|
| W4-01 | Ledger, refunds, payouts (MP-S3) | NOT_STARTED |
| W4-02 | OD-18 CRM migration | NOT_STARTED |
| W4-03 | Employer contracts (MP-MON-12) | NOT_STARTED |

Separate business GO per master plan §11.

---

## Quick reference — must not start until approved

- `orders` / `/api/orders/checkout` → **Wave 3 / Form F**
- Production payment providers → **OD-01 + MP-S3**
- `ENABLE_MONETIZATION_*` in prod → **OD-05 signed**
- Historical migration 0040 rewrite → **explicit Engineering exception only**
