# Owner sign-off packet — required for production

Engineering **cannot** fabricate signatures. Print or digitally sign each form below.
Templates: `FORMS_A_F_TEMPLATES.md`.

## Minimum for CONDITIONAL GO (monetization OFF)

Sign and file:

| Form | Decision | Notes |
| --- | --- | --- |
| A | APPROVE | Phase 1 acceptance of workspace features in scope |
| B | APPROVE | Confirm monetization flags stay **off** in production |
| C | APPROVE | Rollout: staging first, then production with fail-closed live apply |
| D | DEFER or APPROVE | DEFER if no staging PSP keys yet |
| E | APPROVE | Authorize commit/release of Alembic 0053–0074 + remediation tree |
| F | **DEFER** | Required only to turn on checkout / live PSP |

After signatures, set production env from `.env.production.example` and deploy.

## To enable paid checkout later

1. Sign Form F = APPROVE  
2. Configure Razorpay or Stripe live/sandbox keys  
3. Set `PAYMENT_PROVIDER=razorpay|stripe` with live/sandbox secrets (`null` only while monetization flags stay off)  
4. Set `ENABLE_MONETIZATION_CHECKOUT_V2=true` and `ALLOW_LIVE_EXTERNAL_ACTIONS=true` only with Form F  

## Signature log (fill by hand)

| Form | Decision | Signer | Date | Initials |
| --- | --- | --- | --- | --- |
| A | | | | |
| B | | | | |
| C | | | | |
| D | | | | |
| E | | | | |
| F | DEFER / APPROVE | | | |
