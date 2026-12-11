# Open decisions register

**Version:** 1.3 · **Date:** 2026-11-07  
**Pin:** `socialapp` @ `d2f6d08` · dirty **105** paths  
**Traceability:** [`../MASTER_PLAN_TRACEABILITY.md`](../MASTER_PLAN_TRACEABILITY.md) §B, §G

Statuses: **DECIDED** | **OPEN** | **EXTERNAL REVIEW** | **DRAFT (not approved)**

---

| ID | Topic | Status | Blocks Phase 2? | Owner | Evidence / next step |
|----|-------|--------|-------------------|-------|----------------------|
| OD-01 | Payment provider policy | **OPEN** | **Yes** (staging) | Finance + Eng. **UNASSIGNED** | [`PHASE_2_NONPROD_PROVIDER_POLICY_DRAFT.md`](./PHASE_2_NONPROD_PROVIDER_POLICY_DRAFT.md) Form D |
| OD-02 | Legal entity, currency | **OPEN** | Prod catalogue/prices | Finance **UNASSIGNED** | |
| OD-03 | Prices + publisher | **OPEN** | Customer-visible prices | Product + Finance **UNASSIGNED** | |
| OD-04 | Legacy plan→SKU mapping | **OPEN** | Backfill | **UNASSIGNED** | Empty table OK in Ph1 |
| OD-05 | Feature flags | **OPEN** | **Yes** | Engineering **UNASSIGNED** | [`OD_05_FEATURE_FLAG_DECISION_DRAFT.md`](./OD_05_FEATURE_FLAG_DECISION_DRAFT.md) Form B |
| OD-06 | Internal Agent RBAC sign-off | **OPEN** (tech) | Staff rollout | Engineering **UNASSIGNED** | Implementation exists; sign Form A1 |
| OD-07 | Training | **DECIDED** | No | Business | No fourth portal |
| OD-08 | Employer portal | **DECIDED** | No | Business | Internal only |
| OD-09 | À-la-carte services | **DECIDED** | No | Business | Order model in future phase |
| OD-10 | Trials | **OPEN** | Trial flows | Product + Finance **UNASSIGNED** | |
| OD-11 | Proration | **OPEN** | Up/downgrade | Finance **UNASSIGNED** | |
| OD-12 | Refunds | **EXTERNAL REVIEW** | Phase 3 | Legal + Finance | |
| OD-13 | Commission basis | **OPEN** | Phase 4 | Finance | |
| OD-14 | Payouts | **OPEN** | Phase 4 | Finance | Manual default |
| OD-15 | GST defaults | **EXTERNAL REVIEW** | Order tax snapshot | Accountant **UNASSIGNED** | |
| OD-16 | API routing | **OPEN** (rec.) | Low | Engineering | `/api/staff/*` in use |
| OD-17 | Transactional outbox | **DECIDED** | No | Engineering (2026-12-08) | `domain_outbox` + `order.fulfil` — see [`OD_17_TRANSACTIONAL_OUTBOX.md`](./OD_17_TRANSACTIONAL_OUTBOX.md) |
| OD-18 | CRM unify | **DECIDED** / **PARTIAL** (owner survivorship text only) | No blind merge; no new CRM product | Owner + Eng | Suppression + staged `crm_entity_links` scaffold shipped 2026-12-08. Remaining: owner-approved survivorship field rules before map confirm can rewrite anything (scaffold never rewrites silos). |
| OD-19 | AI finance thresholds | **OPEN** | Phase 5+ | **UNASSIGNED** | |
| OD-20 | AI credentials | **OPEN** | Phase 5+ | **UNASSIGNED** | |
| OD-21 | Tax jurisdiction | **EXTERNAL REVIEW** | | **UNASSIGNED** | |
| OD-22 | PCI scope | **EXTERNAL REVIEW** | | Security **UNASSIGNED** | Hosted checkout target |
| OD-23 | Marketing vs billing consent | **OPEN** | Comms | Legal + Product **UNASSIGNED** | |
| OD-MP-MON-12 | Employer Contract Management (MP-MON-12) | **DECIDED — CLOSED OUT OF SCOPE** | No | Owner (2026-12-08) | No direct employer-contract / placement-fee / RPO billing model. Do not implement. Preserve job discovery + employer info + candidate/institute/partner commerce. [`OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`](./OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md) |
| OD-MP-MON-03 | Discounts / Promotions (MP-MON-03) | **DECIDED — CLOSED OUT OF SCOPE** | No | Owner (2026-12-08) | No coupons, promo campaigns, %/fixed discounts, referral discounts, festival offers, or promo pricing engines. Fixed catalogue pricing preserved. [`OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md`](./OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md) |

**Implementation in code does not close OPEN items** (e.g. OD-05 flags default false in `config.py`).
