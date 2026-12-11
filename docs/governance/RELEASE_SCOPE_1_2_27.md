# Release scope — ApplyX AI 1.2.27 (production candidate)

## In scope (shipped when CONDITIONAL GO is owner-authorized)

- Candidate registration, login, profile, preferences
- Resume upload/library (free plan: 1 library resume; paid packages per catalogue when later enabled)
- Job discovery / marketplace browsing (read paths)
- Job matching / ranker (heuristic + learned blend when model present)
- Application preparation, tracking, mock destinations
- Mock interviews and included live-interview coaching tools
- Institute / partner / internal-agent surfaces already in tree
- Fail-closed live external apply, signup automation, and Playwright by default

## Explicitly OUT of scope for this release

| Capability | Control |
| --- | --- |
| 10-agent AI workforce | Not implemented; removed from public marketing |
| Live monetization / checkout v2 | `ENABLE_MONETIZATION_CHECKOUT_V2=false` until **signed Form F = APPROVE** |
| Live board/ATS submit (LinkedIn, Naukri, Facebook, Greenhouse, …) | `DESTINATION_INTEGRATIONS_ENABLED` / `PLAYWRIGHT_RUNTIME_ENABLED` off + `ALLOW_LIVE_EXTERNAL_ACTIONS=false` |
| Job-site signup automation | `JOB_SIGNUP_AUTOMATION_ENABLED=false` |
| Null payment provider while selling | Forbidden: `PAYMENT_PROVIDER=null` only while both monetization flags are false |
| Employer Contract Management (MP-MON-12) | **CLOSED — OUT OF SCOPE** (2026-12-08 owner decision). Not a release blocker. No employer placement-fee / talent-contract / RPO billing. Job discovery + employer info preserved. |
| Discounts / Promotions (MP-MON-03) | **CLOSED — OUT OF SCOPE** (2026-12-08 owner decision). Not a release blocker. No coupons, promo campaigns, or discount engines. Fixed catalogue pricing preserved. |
| Final pending inventory | [`FINAL_PENDING_INVENTORY_1_2_27.md`](./FINAL_PENDING_INVENTORY_1_2_27.md) — classified remaining work after 2026-12-08 scope correction |

## Payment vs career-automation authorization

These are **independent**:

1. **Payments** — Form F + monetization flags + real PSP (`razorpay`/`stripe`)  
2. **Live career automation** — separate approval + `ALLOW_LIVE_EXTERNAL_ACTIONS` + destination/Playwright/signup flags  

Enabling checkout does **not** authorize live job submissions or account creation.

## Acceptance for CONDITIONAL GO

1. Owner signs Forms A–E (and Form F as DEFER if monetization stays off). **DEFER requires a signature.**  
2. Production/staging env matches `.env.production.example` (PostgreSQL + Redis; monetization off).  
3. No public copy claims a live multi-agent workforce.  
4. Alembic head **0074** applied on the target database after backup.

## Full GO (later)

Requires Form F = APPROVE + PSP sandbox certification if selling, permanent AI-workforce decision, and hosted load acceptance as needed.
