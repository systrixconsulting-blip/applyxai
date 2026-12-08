# PSP sandbox certification checklist (Form F)

Use only after Form F = APPROVE. Keep monetization flags **off** until every row is PASS.

## Policy (code-verified)

- `PAYMENT_PROVIDER=null` is allowed in production **only** while `ENABLE_MONETIZATION_CATALOGUE` and `ENABLE_MONETIZATION_CHECKOUT_V2` are both false.
- Enabling either monetization flag requires `PAYMENT_PROVIDER=razorpay|stripe` and secrets.
- `PAYMENT_DEV_INSTANT_CHECKOUT` is forbidden when `APP_ENV=production`.
- Checkout enablement does **not** require and must **not** set `ALLOW_LIVE_EXTERNAL_ACTIONS`.

## Razorpay (preferred default)

| Step | Evidence | Pass? |
| --- | --- | --- |
| Sandbox key id + secret in host secrets (not git) | Ops ticket | |
| `PAYMENT_PROVIDER=razorpay` | Env review | |
| `PAYMENT_DEV_INSTANT_CHECKOUT=false` | Env review | |
| Create order via `/billing/checkout` or catalogue checkout v2 | Staging HAR / logs | |
| Webhook signature verified with `PAYMENT_WEBHOOK_SECRET` | Staging test payment | |
| Failed payment does not grant plan | Negative test | |
| Refund / cancel path documented | Ops runbook | |
| Live apply/signup still refuse with `ALLOW_LIVE_EXTERNAL_ACTIONS=false` | Containment test | |

## Stripe (alternate)

| Step | Evidence | Pass? |
| --- | --- | --- |
| Test mode publishable + secret keys | Ops ticket | |
| `PAYMENT_PROVIDER=stripe` | Env review | |
| Webhook endpoint + signing secret | Stripe dashboard | |
| Checkout session completes and grants plan once | Staging | |
| Idempotent webhook handling | Duplicate event test | |
| Live apply/signup still refuse | Containment test | |

## Production enable sequence (payments only)

1. Form F signed APPROVE  
2. Sandbox PASS above  
3. Set `PAYMENT_PROVIDER` + secrets  
4. Set `ENABLE_MONETIZATION_CATALOGUE` / `ENABLE_MONETIZATION_CHECKOUT_V2` per Form F  
5. Keep `ALLOW_LIVE_EXTERNAL_ACTIONS=false` unless a separate career-automation approval exists  
6. Restart API + workers; smoke checkout on staging before live traffic  
