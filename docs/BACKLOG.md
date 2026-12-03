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
