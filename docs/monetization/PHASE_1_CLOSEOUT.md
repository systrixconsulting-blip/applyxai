# Phase 1 closeout report

**Status:** **IMPLEMENTATION COMPLETE — AWAITING REVIEW**  
**Date:** 2026-11-07  
**Sessions:** Closeout + **formal review package** (re-verified code/tests; **no Phase 2 code**)

---

## 1. Executive summary

Phase 1 adds an **additive** monetization catalogue (products, versions, price books, published prices), entitlements, staff membership/assignments, admin and candidate catalogue APIs/UI, and Internal Agent shell — **without** order-first checkout, live payment changes, ledger, refunds, or plan/SKU backfill.

Implementation was authorized by **stakeholder Phase 1 GO via chat** on 2026-11-07. That GO authorized **implementation**, not formal completion sign-off and **does not authorize Phase 2**.

**This document is evidence for review.** It does **not** record stakeholder or engineering approval of Phase 1 completion.

---

## 2. Scope authorized

| Item | Detail |
|------|--------|
| Authorization | Stakeholder chat **GO**, 2026-11-07 |
| Ticket / PR | **UNASSIGNED** — chat only |
| Out of scope (honored) | Checkout v2, production providers, refunds, ledger, CRM merge, invented prices, `plan_sku_mappings` backfill |

---

## 2A. Approval authority (distinct)

| Label | Meaning | Status |
|-------|---------|--------|
| **A. Phase 1 implementation GO** | Chat 2026-11-07 — authorized coding Phase 1 | **Recorded** |
| **B. Phase 1 completion acceptance** | Formal review/sign-off on this closeout | **PENDING** — §15 |
| **C. Phase 2 implementation GO** | Orders, checkout v2, fulfilment, etc. | **Not granted** — seven-gate NO-GO |

---

## 3. Repository snapshot (formal review session)

| Field | Value |
|-------|--------|
| Branch | `socialapp` |
| Commit | `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` |
| Working tree | **Dirty — 105 paths** (48 deleted, 32 modified/staged, 25 untracked) |
| Alembic head | `0041` (`20261107_0041_monetization_catalogue_staff.py`) |
| Dev DB (`alembic current`) | **0041 (head)** on SQLite |

**Dirty-tree handling:** Monetization work is **not isolated in a clean commit** at `d2f6d08`; mixed deletes/edits and untracked `docs/monetization/` remain. Owner must agree branch/commit strategy before merge (checklist §0b–0c).

**Phase 2 domain check:** No generic `orders` / `order_items` models (only existing `live_interview_orders`).

**Note:** `alembic heads` from `backend/` without `PYTHONPATH` can error loading old revisions; `alembic current` on configured dev DB shows **0041 (head)**.

---

## 3A. Functional acceptance evidence matrix

| ID | Requirement | Result | Source | Test / evidence |
|----|-------------|--------|--------|-----------------|
| **DB-01** | Tables in migration 0041 | **PASS** | `20261107_0041_*.py` | Schema inspect |
| **DB-02** | FKs, uniques, indexes | **PASS** | Migration 0041 | `uq_products_sku`, `uq_staff_members_user_id`, etc. |
| **DB-03** | `amount_cents` integer minor units | **PASS** | `product_prices` | Model + migration |
| **DB-04** | `plan_sku_mappings` empty (no OD-04 backfill) | **PASS** | Migration + policy | No seed/backfill in 0041 |
| **BE-01** | `catalogue_service` published-only list | **PASS** | `catalogue_service.py` | `test_published_price_required_*`, `test_draft_product_hidden_*` |
| **BE-02** | `pricing_service` refuses unapproved/unpublished | **PASS** | `pricing_service.py` | `resolve_published_price` + approve/publish workflow test |
| **BE-03** | `pricing_admin_service` approve before publish | **PASS** | API + test | `test_price_approve_publish_workflow` |
| **BE-04** | Catalogue flag OFF → empty list | **PASS** | `api/catalogue.py` | `test_catalogue_flag_off_returns_empty` |
| **BE-05** | No checkout POST on catalogue routes | **PASS** | `api/catalogue.py` | Code: GET only (+ price read) |
| **BE-06** | `entitlement_service` | **PASS** | Service + test | `test_entitlement_grant` |
| **BE-07** | Staff membership required | **PASS** | `deps.require_staff_member` | `test_staff_api_requires_membership`, `test_admin_without_staff_*` |
| **BE-08** | Assignment for candidate PII | **PASS** | `staff_service` + test | `test_staff_candidate_assignment_enforced` |
| **BE-09** | Staff suspend/revoke on next request | **PASS** | `active_membership` filters ACTIVE | `test_suspended_staff_*`, `test_revoked_assignment_*` |
| **BE-10** | Legacy billing unchanged | **PASS** | `billing_service`, `api/billing.py` | `test_billing_api.py` (17 tests) |
| **BE-11** | `/api/internal/*` unchanged | **PASS** | `main.py` | No staff routes under `/api/internal` |
| **FE-01** | `/admin/catalogue` | **PASS** | `App.tsx`, `AdminCataloguePage` | Typecheck + build |
| **FE-02** | Draft/approve/publish UI | **PASS** | `pages/admin/Catalogue.tsx` | Manual/code |
| **FE-03** | `/app/catalogue` shell | **PASS** | `CandidateCataloguePage` | Typecheck + build |
| **FE-04** | `/internal` + `RequireInternalAgent` | **PASS** | `session.tsx`, `App.tsx` | Typecheck + build |
| **FE-05** | Staff grant **admin UI** | **PARTIAL** | `/admin/staff` grant forms | List/revoke still API-only |
| **FE-06** | Institute/partner routes preserved | **PASS** | `App.tsx` guards | `test_institute_partner.py` |
| **REG-01** | GST regression | **PASS** | Tests | 10 passed (review session) |
| **REG-02** | Institute/partner | **PASS** | Tests | 22 passed |
| **REG-03** | Full vitest | **PARTIAL** | `components.test.tsx` | 147 pass, **1 fail** (LoginPage label — unrelated) |
| **REG-04** | SQLite migration full-chain | **FAIL** | `test_migrations.py` | Fails **during 0039→0040**, not 0041 (see §10) |
| **REG-05** | PostgreSQL migration matrix | **NOT RUN** | `TEST_POSTGRES_URL` unset | |

---

## 4. Migration 0041 — schema summary

| Table | Purpose |
|-------|---------|
| `products` | SKU, segment, status, fulfilment ref, entitlements JSON |
| `product_versions` | Versioned product lifecycle |
| `price_books` | Currency, segment, status |
| `product_prices` | `amount_cents` (integer minor units), draft/approve/publish |
| `plan_sku_mappings` | Legacy bridge — **empty by policy** (OD-04) |
| `entitlements` | Per-user grants parallel to plan limits |
| `staff_members` | `uq_staff_members_user_id` |
| `staff_candidate_assignments` | Assignment scope + status |

**Constraints (high level):** `uq_products_sku`, `uq_product_versions_product_version`, `uq_price_books_code`, `uq_plan_sku_mappings_plan_id`, FKs with CASCADE/RESTRICT as defined in migration.

**Downgrade:** Drops all Phase 1 tables (data loss on disposable DB only). **Downgrade not executed** in this session.

**PostgreSQL:** `TEST_POSTGRES_URL` not set; migration matrix against PostgreSQL **not run** (see regression report).

---

## 5. Backend — models, services, APIs

| Layer | Paths |
|-------|--------|
| Models | `backend/app/models/monetization.py`, enums in `backend/app/models/enums.py` |
| Services | `catalogue_service`, `pricing_service`, `pricing_admin_service`, `entitlement_service`, `staff_service` |
| Routers | `admin_catalogue`, `catalogue`, `staff`, `admin_staff` registered in `main.py` |
| Deps | `require_staff_member`, `require_staff_permission` in `deps.py` |
| Workspace | `internal_agent`, staff role/permissions on `UserOut` |

**Candidate catalogue:** `ENABLE_MONETIZATION_CATALOGUE` required; returns **empty** when OFF or when no published product + published price (tested).

**Pricing:** Publish rejected until approve (422); resolution uses approved/published states.

**Staff:** `/api/staff/me` returns 403 without membership; `is_admin` **does not** grant staff API access (tested).

**Legacy billing:** `/api/billing/checkout`, `/confirm`, plans, subscriptions, payments, webhooks — **unchanged**; no checkout on catalogue routes.

**Machine routes:** `/api/internal/*` registration preserved (outreach, etc.).

---

## 6. Frontend

| Route | Component | Notes |
|-------|-----------|--------|
| `/admin/catalogue` | `AdminCataloguePage` | Products, price books, draft/approve/publish |
| `/app/catalogue` | `CandidateCataloguePage` | Read-only; empty state |
| `/internal/*` | `RequireInternalAgent` + `AppShell` variant `internal` | Dashboard, assigned candidates |

**Staff grant admin UI:** **Not implemented** — assignments/memberships via `/api/admin/staff/*` only. Treated as **documented operational limitation**, not a Phase 1 schema/API blocker (RBAC foundation delivered; UI increment can follow stakeholder priority).

---

## 7. RBAC

| Item | Status |
|------|--------|
| Design | [`INTERNAL_AGENT_RBAC_PROPOSAL.md`](./INTERNAL_AGENT_RBAC_PROPOSAL.md) v0.2 |
| Engineering sign-off | **PENDING** (checklist §2) |
| Implementation | Membership, permissions JSON, assignment enforcement in API + tests |

---

## 8. Feature flags

| Flag | Default | In code | OD-05 approval |
|------|---------|---------|----------------|
| `ENABLE_MONETIZATION_CATALOGUE` | `False` | `config.py` | **OPEN** |
| `ENABLE_MONETIZATION_CHECKOUT_V2` | `False` | `config.py` (reserved Phase 2) | **OPEN** |

Flags are **implementation placeholders**; do not enable in production without OD-05 + release process.

---

## 9. Backward compatibility

- Legacy `plans` / `subscriptions` / `payments` / `billing_events` untouched.
- Institute and partner routes and models preserved.
- No `plan_sku_mappings` backfill.

---

## 10. Test matrix (formal review session)

See [`PHASE_1_REGRESSION_TEST_REPORT.md`](./PHASE_1_REGRESSION_TEST_REPORT.md) for commands and exit codes.

**Summary (2026-11-07 review re-run):** Backend targeted bundle **79 passed**; frontend typecheck/build **OK**; vitest **147 passed, 1 failed** (LoginPage); SQLite full-chain migration **failed during `0039→0040`** (`20261024_0040_leftovers_closeout.py` — SQLite `add_column` + FK/index path); **0041 not reached** in that test path; PostgreSQL **NOT RUN**.

### Migration failure diagnosis

| Question | Answer |
|----------|--------|
| Failing test | `test_upgrade_matches_models_then_downgrade_cleans_up[sqlite]` |
| Last logged revision | `0039 → 0040` (does not log `0040 → 0041`) |
| Is 0041 the cause? | **No** — failure occurs **before** 0041 applies |
| Likely cause | Historical **0040** SQLite DDL (FK columns on existing tables), not Phase 1 monetization migration |
| Dev DB state | Incremental DB at **0041 head** (separate from pytest tmp full-chain) |
| Fix applied? | **No** — historical migrations not altered per policy |

---

## 11. Known limitations

| Limitation | Severity |
|------------|----------|
| Dirty tree / uncommitted monetization | **Merge risk** |
| Checklist prerequisites 2–6 unsigned | **Governance** |
| Staff grant **admin UI** API-only | **Operational** |
| Customer-visible prod catalogue | Blocked by OD-02, OD-03, flag, published prices |
| Checkout from catalogue | Phase 2 + OD-05 |
| OD-04 empty bridge | By design |
| Vitest `LoginPage` label query | Unrelated to Phase 1 |
| `test_migrations` SQLite full upgrade | Fails on **0040** upgrade in fresh DB; **0041 untested** by that harness |

---

## 12. Unresolved decisions

[`OPEN_DECISIONS.md`](./OPEN_DECISIONS.md) — OD-01, OD-02, OD-03, OD-04, OD-05, OD-06 tech sign-off, OD-17, etc. remain **OPEN**.  
OD-05 proposal package: [`OD_05_FEATURE_FLAG_DECISION_DRAFT.md`](./OD_05_FEATURE_FLAG_DECISION_DRAFT.md) (**not decided**).

---

## 13. Rollback

1. Revert code deploying migration 0041 (only on environments where 0041 applied and no business data in new tables).
2. Keep flags **OFF**.
3. Legacy billing and plans continue regardless of catalogue tables if APIs are not called.
4. **Do not** delete historical payments/subscriptions.

---

## 14. Phase 1 acceptance checklist

| Criterion | Met? | Evidence |
|-----------|------|----------|
| Additive migration 0041 | Yes | Migration file + `alembic current` |
| Catalogue + pricing APIs | Yes | Code + `test_monetization_phase1.py` |
| Candidate safety (no DRAFT leak) | Yes | Tests |
| Staff RBAC foundation | Yes | Tests + APIs |
| Admin catalogue UI | Yes | Routes in `App.tsx` |
| Candidate catalogue shell | Yes | `/app/catalogue` |
| Internal Agent shell | Yes | `/internal` |
| Legacy billing regression | Yes | `test_billing_api.py` |
| Institute/partner regression | Yes | `test_institute_partner.py` |
| GST regression | Yes | GST tests |
| Engineering sign-off RBAC/governance | **No** | Checklist §2–6 |
| Stakeholder completion sign-off | **No** | Fields below |
| Clean git state | **No** | 105-path dirty tree |

---

## 15. Review and approval (UNASSIGNED)

**Completion acceptance (B)** — all rows pending; do not treat implementation GO (A) as completion.

| Role | Scope | Name | Decision | Date | Evidence |
|------|-------|------|----------|------|----------|
| **Engineering** | RBAC, permissions, migration safety, API compatibility | **UNASSIGNED** | ☐ Accept ☐ Reject ☐ Defer | **TBD** | §3A, regression report |
| **Product** | SKU taxonomy, catalogue scope | **UNASSIGNED** | ☐ Accept ☐ Reject ☐ Defer | **TBD** | Checklist §3 |
| **Finance** | Price governance, currency design | **UNASSIGNED** | ☐ Accept ☐ Reject ☐ Defer | **TBD** | Checklist §4–5 |
| **Sponsor** | **Phase 1 completion acceptance (B)** | **UNASSIGNED** | ☐ Complete ☐ Partial ☐ Not complete | **TBD** | This document |

---

## 16. Phase 2 authorization

**Phase 1 chat GO does not authorize Phase 2.** See [`PHASE_2_GATE_GAP_REPORT.md`](./PHASE_2_GATE_GAP_REPORT.md).
