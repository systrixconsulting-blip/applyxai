# PSP sandbox certification checklist (Form F)

Use only after Form F = APPROVE. Keep monetization flags **off** until every row is PASS.

## Razorpay (preferred default)

| Step | Evidence | Pass? |
| --- | --- | --- |
| Sandbox key id + secret in production host secrets (not git) | Ops ticket | |
| `PAYMENT_PROVIDER=razorpay` | Env review | |
| `PAYMENT_DEV_INSTANT_CHECKOUT=false` | Env review | |
| Create order via `/billing/checkout` or catalogue checkout v2 | Staging HAR / logs | |
| Webhook signature verified with `PAYMENT_WEBHOOK_SECRET` | Staging test payment | |
| Failed payment does not grant plan | Negative test | |
| Refund / cancel path documented | Ops runbook | |

## Stripe (alternate)

| Step | Evidence | Pass? |
| --- | --- | --- |
| Test mode publishable + secret keys | Ops ticket | |
| `PAYMENT_PROVIDER=stripe` | Env review | |
| Webhook endpoint + signing secret | Stripe dashboard | |
| Checkout session completes and grants plan once | Staging | |
| Idempotent webhook handling | Duplicate event test | |

## Production enable sequence

1. Form F signed APPROVE  
2. Sandbox PASS above  
3. Set `ENABLE_MONETIZATION_CATALOGUE` / `ENABLE_MONETIZATION_CHECKOUT_V2` per Form F scope  
4. Set `ALLOW_LIVE_EXTERNAL_ACTIONS=true` only if Form F authorizes live payment side effects  
5. Restart API + workers; smoke checkout on staging mirror before live traffic  

**Null provider and `PAYMENT_DEV_INSTANT_CHECKOUT` are forbidden in `APP_ENV=production`.**
