# Owner sign-off packet — ApplyX AI 1.2.27 (restricted release)

Engineering **cannot** fabricate signatures. Print or digitally sign each form.
Templates: `FORMS_A_F_TEMPLATES.md`.

## Signature rule (including DEFER)

Every Form A–F listed below must receive a recorded Decision of **APPROVE**, **REJECT**, or **DEFER**, with signer name, role, date, and initials/signature.

**DEFER still requires a signature.** It means the owner consciously postpones the unlock; it is not an unsigned gap.

## Restricted 1.2.27 decisions (recommended)

| Form | Decision | Meaning |
| --- | --- | --- |
| **A** | APPROVE | Accept in-scope workspace features for this release |
| **B** | APPROVE | Monetization flags remain **disabled** in production |
| **C** | APPROVE | Staging-first rollout; fail-closed live apply |
| **D** | APPROVE or DEFER | Owner records one; DEFER if no staging PSP keys yet |
| **E** | APPROVE | Authorize release source + Alembic 0053–0074 |
| **F** | **DEFER** | Monetization / live checkout remain disabled |

## Minimum for CONDITIONAL GO → authorized staging then production

1. Signed Forms A, B, C, E with decisions above  
2. Form D signed as APPROVE or DEFER  
3. Form F signed as **DEFER** (or APPROVE only if enabling paid checkout)  
4. Staging acceptance recorded (see `STAGING_DEPLOYMENT_RUNBOOK.md`)  
5. Production env from `.env.production.example` with monetization OFF  

## Payment provider policy (verified in Settings)

| Condition | Allowed `PAYMENT_PROVIDER` |
| --- | --- |
| `ENABLE_MONETIZATION_CATALOGUE=false` **and** `ENABLE_MONETIZATION_CHECKOUT_V2=false` | `null` **or** `razorpay`/`stripe` with secrets |
| Either monetization flag `true` | `razorpay` or `stripe` with `PAYMENT_KEY_ID`, `PAYMENT_SECRET`, `PAYMENT_WEBHOOK_SECRET` |
| `APP_ENV=production` | `PAYMENT_DEV_INSTANT_CHECKOUT` must be `false` |

## External action authorization (separate from payments)

| Control | Authorizes |
| --- | --- |
| Form F + `ENABLE_MONETIZATION_*` + real PSP | Paid catalogue / checkout only |
| `ALLOW_LIVE_EXTERNAL_ACTIONS` + destination/Playwright/signup flags | Live job apply, portal signup, LinkedIn/Naukri/Facebook/ATS automation |

**Payment enablement must not set `ALLOW_LIVE_EXTERNAL_ACTIONS=true`.** Career automation needs its own governance.

## To enable paid checkout later (Form F = APPROVE)

1. Complete `PSP_SANDBOX_CHECKLIST.md`  
2. Set `PAYMENT_PROVIDER=razorpay|stripe` + secrets  
3. Set `ENABLE_MONETIZATION_CATALOGUE` / `ENABLE_MONETIZATION_CHECKOUT_V2` per Form F scope  
4. Leave `ALLOW_LIVE_EXTERNAL_ACTIONS=false` unless a separate career-automation approval exists  

## Signature log (fill by hand — do not fabricate)

| Form | Decision | Signer | Role | Date | Initials |
| --- | --- | --- | --- | --- | --- |
| A | APPROVE | | | | |
| B | APPROVE | | | | |
| C | APPROVE | | | | |
| D | APPROVE / DEFER | | | | |
| E | APPROVE | | | | |
| F | DEFER / APPROVE | | | | |
