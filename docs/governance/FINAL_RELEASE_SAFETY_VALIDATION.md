# Final release safety validation — ApplyX AI 1.2.27

Date: 2026-12-08  
Repository: `D:\xampp\htdocs\applyxainew`  
Branch: `socialapp`  
Version: 1.2.27  
Committed HEAD at validation start: `0db18ad722ce5f3d5caa1d1aeab405b7f2294911`  
Working tree: safety-validation delta uncommitted (config decoupling + governance docs); **not pushed**  

## Focused regression (this validation)

| Suite | Result |
| --- | --- |
| `test_settings.py` + `test_external_actions_containment.py` + `test_orders_checkout_v2.py` + `test_isolation.py` | **32 passed** |
| Frontend `npm run build` | **PASS** |
| DEF-018 historical browser pack | **14 passed** (`evidence/r2_browser_def018_closure.txt`) |

## Verdict

| Gate | Status |
| --- | --- |
| Engineering package | **CONDITIONAL GO** |
| Production authorization | **UNAUTHORIZED** until owner Forms + staging acceptance |
| Monetization | **OFF** |
| Live career automation | **OFF** |
| Remote push | **NOT AUTHORIZED** |
| Hosted deploy | **NOT EXECUTED** |

## Documentation contradictions resolved

1. **`PAYMENT_PROVIDER=null` in production** — permitted only while both monetization flags are false; rejected when monetization is enabled. Docs and `.env.production.example` aligned with `Settings._production_requirements`.  
2. **`ALLOW_LIVE_EXTERNAL_ACTIONS` for payments** — removed. Checkout/monetization no longer requires the career-automation break-glass flag. PSP checklist and owner packet updated.  
3. **Form F DEFER** — clarified that DEFER still requires a wet-ink signature.  
4. **RELEASE_SCOPE** previously said null provider is always rejected in production — corrected.

## Payment provider policy (verified)

- Null allowed iff monetization catalogue and checkout v2 are both false.  
- Real PSP required before monetization enablement.  
- `PAYMENT_DEV_INSTANT_CHECKOUT` forbidden in production.  
- Unsafe combinations fail closed at Settings validation / startup.

## External action authorization policy (verified)

- `ALLOW_LIVE_EXTERNAL_ACTIONS` gates destination submit, Playwright live runtime, and job signup only.  
- Monetization flags do not open LinkedIn/Naukri/Facebook/ATS/signup paths.  
- Regression tests assert payment-on + live-flags-off still refuse submit/signup.

## DEF-018

**CLOSED** — evidence `docs/audit/production_remediation_20261207/evidence/r2_browser_def018_closure.txt` (14 passed / 0 failed): login render, auth, dashboard, refresh persistence, logout, mock-destination journey.

## Production env template

`.env.production.example` reviewed against `backend.app.core.config.Settings` for fail-closed restricted release. OpenAPI disabled when `APP_ENV=production` via `main.create_app`.

## Owner signature requirements

Forms A–F must all be signed (APPROVE/REJECT/DEFER). Restricted recommendation: A/B/C/E APPROVE; D APPROVE or DEFER; F DEFER.

## Staging readiness

Runbooks: `STAGING_DEPLOYMENT_RUNBOOK.md`, `RELEASE_ROLLBACK_RUNBOOK.md`. Staging not executed in this validation.
