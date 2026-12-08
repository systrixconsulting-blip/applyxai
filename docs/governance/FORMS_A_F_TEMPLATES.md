# Forms A–F — signature templates (human owners)

These forms authorize gated work. Engineering can ship **flag-off** code; enabling production behaviour requires signed forms.

| Form | Purpose | Unlocks | Signers |
|------|---------|---------|---------|
| **A** | Phase 1 acceptance | Phase 1 “accepted” in traceability | Engineering, Sponsor, Product |
| **B** | OD-05 engineering sign | Monetization flag policy in non-prod | Engineering lead |
| **C** | Rollout plan | Staged enable of catalogue / staff | Product, Engineering, Ops, Sponsor |
| **D** | Non-prod provider policy | Test Razorpay/Stripe keys in staging | Engineering, Finance |
| **E** | Wave / commit packet | Documented local closure commits | Engineering |
| **F** | Phase 2 monetization GO | `ENABLE_MONETIZATION_CHECKOUT_V2` in staging/prod; live order checkout | Sponsor, Product, Finance, Engineering |

## Template (copy per form)

```
Form: [A|B|C|D|E|F]
Date:
Environment: [local | staging | production]
Decision: [APPROVE | REJECT | DEFER]
Scope notes:
Risks accepted:
Flag changes authorized (exact names):
Signer name / role / signature / date:
```

## What Engineering already shipped (flag-off)

- Orders domain + `/api/orders/checkout` behind `ENABLE_MONETIZATION_CHECKOUT_V2` (default **false**).
- Finance ledger MVP + `/api/admin/finance/ledger`.
- ApplyX Connect MVP behind `ENABLE_APPLYX_CONNECT` (default **false**).
- Lever/Ashby destination seeds (pending admin approval; live submit still needs `DESTINATION_INTEGRATIONS_ENABLED`).

## What remains human / hardware blocked

- Forms A–F wet signatures (this packet).
- Phase 17.2 live Docker/Postgres/Redis: enable Intel VT-x in BIOS, install WSL2 kernel, then `docker-compose.dev.yml`.
- Phase 17.3: only after 17.2 live PG + Redis exit gates.
- Production payment keys and `ENABLE_MONETIZATION_*` in prod: Form F + OD-01.
