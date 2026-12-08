# Forms A–F — signature templates (human owners)

These forms authorize gated work. Engineering can ship **flag-off** code; enabling production behaviour requires signed forms.

**Every form that appears in the release packet must be signed**, even when the Decision is **DEFER**.

| Form | Purpose | Unlocks | Signers | 1.2.27 restricted recommendation |
|------|---------|---------|---------|----------------------------------|
| **A** | Phase 1 / release feature acceptance | In-scope workspace accepted | Engineering, Sponsor, Product | **APPROVE** |
| **B** | Monetization flag policy | Confirms catalogue/checkout stay off (or states enablement) | Engineering lead, Sponsor | **APPROVE** (monetization off) |
| **C** | Rollout plan | Staging-first then production | Product, Engineering, Ops, Sponsor | **APPROVE** |
| **D** | Non-prod / staging PSP policy | Test Razorpay/Stripe keys in staging | Engineering, Finance | **APPROVE** or **DEFER** (owner records) |
| **E** | Release source / commit packet | Alembic 0053–0074 + release tree | Engineering, Sponsor | **APPROVE** |
| **F** | Monetization / checkout GO | `ENABLE_MONETIZATION_*` + real PSP | Sponsor, Product, Finance, Engineering | **DEFER** (keep checkout off) |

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

## Flag namespaces (do not conflate)

### Monetization (Form F)

- `ENABLE_MONETIZATION_CATALOGUE`
- `ENABLE_MONETIZATION_CHECKOUT_V2`
- `PAYMENT_PROVIDER` (`null` only while both flags false; else `razorpay`|`stripe`)
- `PAYMENT_KEY_ID` / `PAYMENT_SECRET` / `PAYMENT_WEBHOOK_SECRET`
- `PAYMENT_DEV_INSTANT_CHECKOUT` (must remain false in production)

### Live career automation (separate approval — not Form F alone)

- `ALLOW_LIVE_EXTERNAL_ACTIONS`
- `DESTINATION_INTEGRATIONS_ENABLED`
- `PLAYWRIGHT_RUNTIME_ENABLED`
- `JOB_SIGNUP_AUTOMATION_ENABLED`
- `ENABLE_NAUKRI` (source toggle; still fail-closed without the above)

## What Engineering already shipped (flag-off)

- Orders domain + `/api/orders/checkout` behind `ENABLE_MONETIZATION_CHECKOUT_V2` (default **false**).
- Finance ledger MVP + `/api/admin/finance/ledger`.
- ApplyX Connect MVP behind `ENABLE_APPLYX_CONNECT` (default **false**).
- Destination seeds (live submit still needs destination + Playwright + `ALLOW_LIVE_EXTERNAL_ACTIONS`).

## What remains human blocked

- Wet signatures on Forms A–F (this packet + `OWNER_SIGN_OFF_PACKET.md`).
- Staging acceptance per `STAGING_DEPLOYMENT_RUNBOOK.md`.
- Production payment keys and monetization flags: Form F = APPROVE + `PSP_SANDBOX_CHECKLIST.md`.
