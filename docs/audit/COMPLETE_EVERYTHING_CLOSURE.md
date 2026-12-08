# Complete everything — Partial / Pending closure (2026-12-06)

## Shipped in this tranche (code, flags default OFF)

| Item | Status | How to enable (non-prod) |
|------|--------|---------------------------|
| Live apply path | Hardened | `DESTINATION_INTEGRATIONS_ENABLED` + `PLAYWRIGHT_RUNTIME_ENABLED`; approve Greenhouse/Lever/Ashby destinations |
| ATS adapters (Lever, Ashby) | Seeded pending_review | Admin approve after evidence; LinkedIn/Naukri stay blocked |
| Discovery boards / signup | Expanded signup URL map + assisted-only for aggregator boards | Signup jobs use playbooks; discovery feeds still flag-gated |
| Signup automation | Already present; more board URLs | Playwright + OTP paths unchanged |
| Billing without provider | Dev path | `PAYMENT_DEV_INSTANT_CHECKOUT=true` with null provider (never in production) |
| Desktop-gated UX | Reduced | Web `/job-logins` shows server `JobLoginsCard`; desktop still holds LinkedIn/Naukri local passwords |
| Catalogue order flow | MVP | `ENABLE_MONETIZATION_CATALOGUE` + `ENABLE_MONETIZATION_CHECKOUT_V2` |
| Checkout v2 | MVP | Same flags; `/api/orders/checkout`; candidate Catalogue **Order** button |
| Finance ledger | MVP | `/api/admin/finance/ledger` (no flag) |
| ApplyX Connect | MVP | `ENABLE_APPLYX_CONNECT=true` |
| Phase 17.2 | Local non-Docker already PASS WITH LIMITATIONS | Owner: BIOS VT-x + WSL2 for live containers |
| Phase 17.3+ | Plan only | Blocked until 17.2 live PG/Redis gates |
| Forms A–F | Templates | [`docs/governance/FORMS_A_F_TEMPLATES.md`](../governance/FORMS_A_F_TEMPLATES.md) |

## Alembic

Head includes **0072** (`orders`, `order_items`, `order_events`, `fulfilment_jobs`, `finance_ledger_entries`, `connect_*`, Lever/Ashby destination seeds).

## Explicitly not enabled in production by this work

- `ENABLE_MONETIZATION_CHECKOUT_V2`
- `ENABLE_APPLYX_CONNECT`
- `DESTINATION_INTEGRATIONS_ENABLED` / live ATS submit
- Real Razorpay/Stripe keys
- Docker/WSL2 runtime (hardware)

## Owner unblock checklist

1. Sign Forms A–F as needed ([templates](../governance/FORMS_A_F_TEMPLATES.md)).
2. Enable VT-x + WSL2; bring up `docker-compose.dev.yml`; clear PG skips + Celery ping.
3. Authorize Phase 17.3 per [`docs/planning/PHASE17_3_EXECUTION_PLAN.md`](../planning/PHASE17_3_EXECUTION_PLAN.md).
4. Form F before flipping checkout v2 or Connect in staging/prod.
