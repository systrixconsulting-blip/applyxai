# Owner decision — MP-MON-03 Discounts and Promotions

**Status:** **CLOSED — OUT OF SCOPE** (not implemented)  
**Date:** 2026-12-08  
**Authority:** Owner-approved business scope correction  
**VERSION:** unchanged (`1.2.27`)

---

## Decision

ApplyX AI **does not** require a discounts / promotions engine.

**MP-MON-03 — Discounts and Promotions** is therefore **not applicable**. Mark as **CLOSED — OUT OF SCOPE**. Do **not** treat it as pending development, a release blocker, or a future implementation commitment.

## Explicitly out of scope (do not build)

- Coupon codes
- Promotional campaigns
- Percentage or fixed-value discounts
- Referral discounts (candidate promo codes — distinct from partner referral commissions)
- Festival offers
- Promotional pricing engines

## Explicitly preserved (in scope — unchanged)

- Product catalogue and **fixed** pricing / price books
- Subscription management
- GST calculations
- Checkout and payment infrastructure
- Financial ledger
- Partner commissions and payouts (channel referral economics — not coupon discounts)
- Candidate, institute, and partner commercial functionality
- AI workforce, job discovery, application management

## Related

- **MP-MON-12** Employer Contract Management remains **CLOSED — OUT OF SCOPE** ([`OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`](./OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md)).

## Engineering rules

1. Do not implement MP-MON-03.
2. Do not delete existing database records, models, or services without dependency review and approval.
3. Remove MP-MON-03 from pending inventories, blockers, and future build plans.
4. Keep VERSION unchanged.

## Traceability

| Artifact | Update |
|----------|--------|
| [`../MASTER_PLAN_TRACEABILITY.md`](../MASTER_PLAN_TRACEABILITY.md) | MP-MON-03 → **N/A (CLOSED — OUT OF SCOPE)** |
| [`../BACKLOG.md`](../BACKLOG.md) | W4-04 closed out of scope; removed from deferred lists |
| [`../MASTER_PROJECT_PLAN.md`](../MASTER_PROJECT_PLAN.md) | Discounts/promotions marked out of scope; fixed prices retained |
| [`OPEN_DECISIONS.md`](./OPEN_DECISIONS.md) | OD-MP-MON-03 recorded as DECIDED |
| [`../governance/FINAL_PENDING_INVENTORY_1_2_27.md`](../governance/FINAL_PENDING_INVENTORY_1_2_27.md) | Listed under out-of-scope requirements |
