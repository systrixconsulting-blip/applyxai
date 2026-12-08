# Governance Owner Actions (DEF-004)

Engineering **must not** sign, simulate, or fabricate Forms A–F. Templates: `docs/governance/FORMS_A_F_TEMPLATES.md`.

| Form | Purpose | Approver(s) | Supporting evidence owners should attach | Status | Features blocked until approval |
| --- | --- | --- | --- | --- | --- |
| **A** | Phase 1 acceptance | Engineering, Sponsor, Product | Traceability matrix, remediation closure packet, certification matrix | **UNSIGNED** | Formal “Phase 1 accepted” claim in governance/traceability |
| **B** | OD-05 engineering sign (monetization flag policy in non-prod) | Engineering lead | Flag inventory, default-off proof, security containment report | **UNSIGNED** | Non-prod monetization flag policy sign-off |
| **C** | Rollout plan | Product, Engineering, Ops, Sponsor | Staged enablement plan, rollback, monitoring | **UNSIGNED** | Staged catalogue/staff enablement beyond flag-off code |
| **D** | Non-prod provider policy | Engineering, Finance | Test Razorpay/Stripe key handling procedure, secrets storage plan | **UNSIGNED** | Connecting real **test** PSP keys in staging |
| **E** | Wave / commit packet | Engineering | `PROPOSED_COMMIT_PLAN.md`, dirty-tree inventory, VERSION policy | **UNSIGNED** | Authorized landing of release hygiene commits (if required by process) |
| **F** | Phase 2 monetization GO | Sponsor, Product, Finance, Engineering | Checkout v2 design, tax/refund posture, incident contacts, DEF-014 packet | **UNSIGNED** | `ENABLE_MONETIZATION_CHECKOUT_V2`, live order checkout, production PSP (DEF-014) |

## Related blockers

- **DEF-014** — live payment configuration blocked until Form F (+ OD-01 as applicable).
- Checkout/monetization UI must remain non-live while unsigned.
- Production deployment remains **NO-GO** independent of engineering suite greens.
