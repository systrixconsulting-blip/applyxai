# Phase 2 pre-implementation design (no code)

**Status:** **DRAFT for review**  
**Date:** 2026-11-07  
**Authority:** Documentation only — **Phase 2 not authorized**

---

## 1. Current assets to extend

| Domain | Location | Reuse in Phase 2 |
|--------|----------|------------------|
| Legacy checkout | `billing_service.py`, `api/billing.py` | Fallback; confirm/webhook patterns |
| Payments | `models/billing.py` — `Payment`, `BillingEvent` | Link payment attempts to `orders` |
| Subscriptions | `models/subscription.py`, `SubscriptionStatus` | Create from paid order; preserve legacy rows |
| Providers | `services/payments/*` (Razorpay, Stripe, null) | Same abstraction for order checkout |
| GST | `gst_service.py` | Snapshot tax on order lines (design TBD) |
| Fulfilment precedent | `live_interview_orders` | Handler registry pattern |
| Usage | `usage_service.py`, `usage_counters` | Extend limits; avoid duplicate meters |
| Jobs | Celery beat/tasks (renewal, notifications) | Renewal orders idempotency |
| Phase 1 catalogue | `monetization.py`, pricing services | Price resolution at order create |
| Idempotency | Billing + webhook dedupe patterns | Order idempotency key scope |

---

## 2. Proposed new domain (why insufficient today)

| Artifact | Why needed | Owner |
|----------|------------|-------|
| `orders` | No generic purchase container; `live_interview_orders` is vertical-specific | Billing |
| `order_items` | Line-level snapshots + fulfilment type | Billing |
| `order_events` | Audit/state machine | Billing |
| `fulfilment_jobs` | Idempotent post-payment dispatch | Operations |
| `fulfilment_events` | Retry/audit | Operations |
| `subscription_events` (optional) | Renewal/cancel audit if not on `billing_events` | Billing |
| `usage_events` (optional) | Event-level idempotency only if counters insufficient | Platform |

**Do not duplicate:** `products`, `product_prices`, `entitlements` (Phase 1).

---

## 3. Order lifecycle (proposed)

States: `DRAFT` → `PENDING_PAYMENT` → `PAYMENT_PENDING` → `PAID` → `FULFILMENT_PENDING` → `FULFILLING` → `FULFILLED` | `CANCELLED` | `PAYMENT_FAILED` | `FULFILMENT_FAILED` | optional minimal `PAYMENT_UNKNOWN`.

| Transition | Trigger | Audit |
|------------|---------|-------|
| → PENDING_PAYMENT | Checkout API + price resolved | `order_events` |
| → PAID | Webhook/confirm only | `order_events` + `billing_events` |
| → FULFILMENT_* | Celery/sync handler | `fulfilment_events` |

**Idempotency:** Unique `(customer_id, idempotency_key)` or user-scoped key on `orders`.

**Order number:** **UNRESOLVED** — sequence vs UUID-derived vs `ORD-YYYY-NNNN`.

---

## 4. Checkout V2 flow (flag ON)

1. `POST /api/orders/checkout` (name TBD) — auth, flag, allowlist.
2. Resolve SKU → product version → published price (server-side cents).
3. GST/tax from `gst_service` rules → **UNRESOLVED** snapshot format (OD-15).
4. Insert order + items transactionally.
5. Create provider session via existing adapter.
6. Return provider URL/client fields.
7. Confirm path reuses webhook + `/confirm` pattern with order_id validation.
8. On PAID → enqueue fulfilment ( **OD-17**: outbox vs commit-then-Celery **OPEN** ).

**Flag OFF:** No new routes called; legacy plan checkout only.

---

## 5. Subscription extensions

- Create `Subscription` (or link table) from paid order for subscription SKUs.
- Store `order_id`, `product_version_id` reference.
- **Do not** migrate existing subscriptions to new product IDs.
- Renewal: Celery task creates renewal **order** with idempotency per period — **UNRESOLVED** coexistence with current `billing_service` renewal.

**Do not implement** until OD-10/11 trials/proration decided.

---

## 6. Fulfilment registry

| Handler | Phase 2 scope |
|---------|----------------|
| `entitlement_activation` | Yes, if SKU in catalogue |
| `live_interview` | Adapter to existing flow |
| `resume_service`, `course_access`, etc. | Only if product catalogue includes them |

Record: `fulfilment_jobs(order_item_id, handler, status, idempotency_key, attempts)`.

---

## 7. Usage

- Continue `usage_service` / `usage_counters` for legacy plans.
- Entitlement limits authoritative only where mapped (OD-04).
- Optional `usage_events` for idempotent source events.
- Internal admin diagnostic: compare plan limit vs entitlement vs counter — log only.

---

## 8. APIs (conceptual)

**Customer:** `POST /api/orders/checkout`, `GET /api/orders`, `GET /api/orders/{id}`, fulfilment status, subscription list/cancel (existing policy).

**Admin:** order list, fulfilment queue, retry with reason, usage diagnostics.

**Staff:** read-only assigned customer orders — permission-gated on `/api/staff/*`.

---

## 9. Tests (Phase 2)

Mirror Phase 2 prompt §13: order integrity, flag routing, webhook idempotency, fulfilment replay, live interview regression, institute/partner unchanged.

---

## 10. Rollback

- Flag OFF.
- No migration downgrade if orders contain data.
- Legacy checkout untouched.

---

## 11. Unresolved questions (owners TBD)

| Question | Owner |
|----------|-------|
| Order number format | Engineering + Finance |
| GST line snapshot vs invoice timing | Finance (OD-15) |
| OD-17 outbox scope for order→fulfilment | Engineering |
| Legacy renewal vs renewal orders | Product + Engineering |
| Minimal PAYMENT_UNKNOWN in Phase 2 vs Phase 3 | Engineering |
| OD-05 flag name final | Engineering |
| OD-01 staging provider | Finance |
