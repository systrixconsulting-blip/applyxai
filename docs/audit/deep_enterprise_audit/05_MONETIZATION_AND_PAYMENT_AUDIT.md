# 05 — Monetization and payment audit

**Documentation:** `docs/monetization/` (16 files)  
**Code:** `backend/app/models/monetization.py`, `catalogue_service.py`, `entitlement_service.py`, `billing.py`, `payments/*`

---

## Feature flags (code defaults)

| Flag | Default | File |
|------|---------|------|
| `ENABLE_MONETIZATION_CATALOGUE` | `false` | `backend/app/core/config.py` L39 |
| `ENABLE_MONETIZATION_CHECKOUT_V2` | `false` | L41 |

**Phase 2 checkout:** No `Order` models or `/api/orders` in tree (per `PHASE_2_GATE_CLOSURE_REVIEW.md`).

---

## Payment providers

| Provider | Purpose | Production today |
|----------|---------|------------------|
| `null` | Instant plan grant (dev) | **Active on server `.env`** (AUDIT-DEEP-002) |
| `razorpay` | Subscriptions + webhooks | Code complete; **not** selected on prod |
| `stripe` | Partial (live interview links) | `STRIPE_NOT_READY` paths in tests/docs |

Mock vs real:

- **`NullProvider`** (`payments/null.py`) — explicitly dev; blocked by validator when `APP_ENV=production`.
- **`RazorpayProvider`** (`payments/razorpay.py`) — real money path; `test_razorpay_util.py`, `test_billing_api.py`.
- **`PAYMENT_DEV_INSTANT_CHECKOUT`** — local only flag (`config.py` L115–116).

---

## Plans and subscriptions

| Capability | Evidence |
|------------|----------|
| Public plan catalogue | `GET /api/plans` — 200 prod/local |
| Admin plan CRUD | `admin.py` `/plans` |
| Billing checkout | `billing.py`; tests in `test_billing_api.py` |
| GST / invoices | `gst_service.py`, migration 0037 |
| Entitlements (Phase 1) | `entitlement_service.py`; `test_monetization_phase1.py::test_entitlement_grant` |

---

## Production vs codebase

| Item | Production | Repo |
|------|------------|------|
| Alembic | **0040** | **0041** monetization_staff |
| Payment provider | `null` | Production validator expects razorpay |
| Catalogue flag | Unknown on server | Defaults false in code |

---

## Governance status

From `PHASE_2_GATE_CLOSURE_REVIEW.md`:

- Phase 1 implementation: **PASS** (code)
- Phase 1 formal acceptance: **FAIL** (no human ACCEPT)
- Phase 2: **NO-GO**

---

## Issues

### AUDIT-DEEP-002 — Null payment provider on live host

(See `01_PRODUCTION_OPERATIONS.md`)

### AUDIT-DEEP-019 — Monetization schema not on production DB

| Field | Value |
|-------|--------|
| **Severity** | HIGH |
| **Evidence** | Prod alembic `0040`; file `20261107_0041_monetization_catalogue_staff.py` |
| **Impact** | Staff/catalogue tables missing or stale on prod |
| **Resolution** | Planned migration window to 0041 after backup |

### AUDIT-DEEP-020 — Refunds / ledger incomplete per master plan

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `docs/MASTER_PROJECT_PLAN.md` Phase 3+ ledger scope not implemented |
| **Impact** | Enterprise finance controls absent |
| **Resolution** | Phase 2+ roadmap only — no code in audit scope |

---

## Verdict

**NO-GO** for monetized production: **null provider + development APP_ENV + migration lag + unsigned Phase gates**.