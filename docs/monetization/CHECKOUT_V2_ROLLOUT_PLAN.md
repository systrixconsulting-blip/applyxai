# Checkout V2 rollout plan

**Status:** **DRAFT — PENDING ENGINEERING / PRODUCT / FINANCE REVIEW**  
**Version:** 0.1 (draft)  
**Date:** 2026-11-07  
**Not approved.** Cursor-authored draft only.

---

## 7.1 Scope

- Introduce **order-first** checkout behind feature flag (proposed `ENABLE_MONETIZATION_CHECKOUT_V2`).
- Use Phase 1 **product**, **price book**, **published price**, and **entitlement** foundations.
- Reuse **`billing_service`** provider abstraction, **`Payment`**, **`BillingEvent`**, webhook/signature verification patterns.
- **Legacy** `/api/billing/checkout` and `/api/billing/confirm` remain default and unchanged when flag OFF.

**Out of scope for this plan:** production provider activation, refunds, ledger, plan/SKU backfill (OD-04).

---

## 7.2 Feature flag

| Property | Proposed value |
|----------|----------------|
| Name | `ENABLE_MONETIZATION_CHECKOUT_V2` (OD-05 **OPEN**) |
| Default production | **OFF** |
| Controls | Order-first routing only |
| Must **not** | Publish products, approve prices, configure prod providers |
| Flag owner (prod) | **UNASSIGNED** — typically Engineering + Sponsor |
| Config location | `backend/app/core/config.py` + env |

Companion flag: `ENABLE_MONETIZATION_CATALOGUE` (Phase 1) — separate; catalogue visibility ≠ checkout.

---

## 7.3 Eligibility

- Product status **published/active** per catalogue rules.
- Price **approved** and **published** with effective window.
- Customer **segment** match.
- Entitlement rules satisfied (when applicable).
- Currency matches price book (OD-02 **OPEN** for prod entity).
- **Rollout allowlist:** dev/staging user IDs or org IDs — **TBD**.
- **No** production customer migration in Stage 0–1.

---

## 7.4 Legacy compatibility

| Rule | Detail |
|------|--------|
| Legacy checkout | `/api/billing/checkout` stays functional |
| Redirects | **No** silent redirect from legacy URLs to V2 |
| Active subscriptions | Legacy lifecycle; no forced re-purchase via orders |
| Historical data | No delete/mutate `plans`, `subscriptions`, `payments`, `billing_events` |
| Plan/SKU bridge | Empty until OD-04 |
| Rollback | Set `ENABLE_MONETIZATION_CHECKOUT_V2=false`; route all checkout to legacy |

---

## 7.5 Provider test policy (draft matrix)

| Environment | Provider | Real money | Approval |
|-------------|----------|------------|----------|
| Unit/integration CI | Null/mock adapter | No | Engineering convention |
| Local dev | Null/default | No | **OPEN** (OD-01) |
| Staging | Sandbox Razorpay/Stripe | No | **PENDING** Finance + Engineering |
| Production | Live keys | — | **Out of scope** for Phase 2 prompt |

- No production keys in CI or committed repos.
- Webhook tests use sandbox/test secrets and signature verification.
- **OD-01 remains OPEN** — this table is **not** provider approval.

---

## 7.6 Rollout stages

| Stage | Owner | Prerequisites | Acceptance metrics | Monitoring | Rollback trigger |
|-------|-------|---------------|-------------------|------------|------------------|
| **0** | Eng. (**UNASSIGNED**) | Phase 2 code behind flag; null provider tests | 100% targeted pytest green; no duplicate charges in tests | CI job | Test flake / payment mock regression |
| **1** | Eng. (**UNASSIGNED**) | OD-05 signed; staging env; allowlist | Successful sandbox checkout E2E for allowlist SKUs | Staging logs, `billing_events` | Error rate > **TBD** |
| **2** | Product + Finance (**UNASSIGNED**) | OD-01 staging credentials; rollout plan signed | Pilot N checkouts reconciled | Webhook lag dashboard **TBD** | Unreconciled payments |
| **3** | Sponsor (**UNASSIGNED**) | Stage 2 evidence + runbook | **TBD** KPIs | Production monitoring | Sponsor call + flag OFF |

**Automated tests:** null/mock provider only — no real money.  
**Staging:** Razorpay/Stripe **sandbox** only after named approval — see §7.5.  
**Production:** Out of scope for Phase 2 prompt; separate OD-01 decision.

---

## 7.7 Failure and uncertainty

- Browser return URL ≠ paid state.
- Webhook/provider API is authoritative (matches existing `billing_service` doctrine).
- Timeouts → pending/uncertain; **no** blind second charge.
- Phase 3 owns full UNKNOWN reconciliation and ledger.

---

## 7.8 Approval table

| Role | Name | Status | Date |
|------|------|--------|------|
| Engineering | **UNASSIGNED** | PENDING | |
| Product | **UNASSIGNED** | PENDING | |
| Finance | **UNASSIGNED** | PENDING | |
| Sponsor | **UNASSIGNED** | PENDING | |
