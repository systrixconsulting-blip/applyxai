# Complete four partials — closure (2026-12-07)

## Scope

Product-complete Job Search, Job Match (learned ranker), Auto Account Creation, and Auto Apply per decisions **1A** (full unattended including LinkedIn/Facebook) and **2B** (real learned ranker).

## Shipped

| Area | Change |
|------|--------|
| Job Search | `JOB_DISCOVERY_ENABLED` default **true**; brief board scrape gated by same flag; `GET /api/jobs/search`; candidate dismiss/restore; MarketplaceBrowse UI |
| Job Match | `learned-1` logistic ranker + bootstrap artifact; embedding cache tables (Alembic **0073**); blend into `refresh_matches` / brief `_populate_match`; `scripts/train_job_ranker.py` |
| Auto signup | `ASSISTED_ONLY_SIGNUP` emptied; LinkedIn/Facebook/aggregator playbooks automatable; OTP/captcha still → `needs_agent` |
| Auto apply | Live flags default **true**; `BLOCKED_HOSTS` emptied; LI/Naukri/FB in `LIVE_APPLY_HOSTS`; server Easy Apply / Naukri / Facebook engines; destination seeds (**0074**); `scripts/approve_live_ats_destinations.py` |

## Flags (config defaults)

- `JOB_DISCOVERY_ENABLED=true`
- `DESTINATION_INTEGRATIONS_ENABLED=true`
- `PLAYWRIGHT_RUNTIME_ENABLED=true`
- `ENABLE_NAUKRI=true`
- `JOB_RANKER_ENABLED=true`

Override to `false` in locked-down production env if required.

## Operator follow-ups

1. Run Alembic to **0074**.
2. `python scripts/train_job_ranker.py` (optional; bootstrap writes on first refresh).
3. `python scripts/approve_live_ats_destinations.py` after destinations exist.
4. Captcha solvers remain out of scope — challenges pause for an agent.
