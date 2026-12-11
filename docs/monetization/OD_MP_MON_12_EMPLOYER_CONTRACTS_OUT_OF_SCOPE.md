# Owner decision — MP-MON-12 Employer Contract Management

**Status:** **CLOSED — OUT OF SCOPE** (not implemented)  
**Date:** 2026-12-08  
**Authority:** Owner-approved business scope correction  
**VERSION:** unchanged (`1.2.27`)

---

## Decision

ApplyX AI **does not** operate a direct employer-contract business model.

**MP-MON-12 — Employer Contract Management** is therefore **not applicable**. Mark as **CLOSED — OUT OF SCOPE**. Do **not** treat it as pending development, a release blocker, or a future implementation commitment.

## Explicitly out of scope (do not build)

- Employer contracts / talent contracts
- Placement success fees billed to employers
- Employer billing / statements / billing schedules
- Managed recruitment / RPO service agreements with employers
- Employer-facing commercial contract workflows

## Explicitly preserved (in scope — unchanged)

- Employer/company **information** and intelligence used for candidates
- Job discovery, matching, recommendations
- Career portal / destination integration (flag-gated as today)
- Candidate account creation for applications
- Application tracking and related candidate flows
- Candidate, **institute**, and **partner** commercial functionality (subscriptions, per-student institute billing, partner referral commissions)

## Engineering rules

1. Do not implement MP-MON-12.
2. Do not delete existing database records, models, or services without dependency review and approval.
3. Remove MP-MON-12 from pending inventories, blockers, and future build plans.
4. Keep VERSION unchanged.

## Traceability

| Artifact | Update |
|----------|--------|
| [`../MASTER_PLAN_TRACEABILITY.md`](../MASTER_PLAN_TRACEABILITY.md) | MP-MON-12 → **N/A (CLOSED — OUT OF SCOPE)** |
| [`../BACKLOG.md`](../BACKLOG.md) | W4-03 closed out of scope; removed from deferred lists |
| [`../MASTER_PROJECT_PLAN.md`](../MASTER_PROJECT_PLAN.md) | Employer talent-contract revenue stream marked out of scope |
| [`OPEN_DECISIONS.md`](./OPEN_DECISIONS.md) | OD-MP-MON-12 recorded as DECIDED |
| [`../governance/FINAL_PENDING_INVENTORY_1_2_27.md`](../governance/FINAL_PENDING_INVENTORY_1_2_27.md) | Listed under out-of-scope requirements |
