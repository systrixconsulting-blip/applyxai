# Requirements traceability matrix — PR-20261207

Maps master-plan / product requirements to implementation and **this audit’s** test status.

| Req ID | Requirement | Code locus | Audit status |
|--------|-------------|------------|--------------|
| MP-S0 | Governance / Forms A–F | `docs/governance/`, monetization packets | **BLOCKED** — human forms unsigned (BACKLOG) |
| MP-S1 | Auth & RBAC | `api/auth.py`, App guards | **PASS WITH LIMITATIONS** — isolation resume test failed |
| MP-S2 | Monetization Phase 2 checkout | `api/orders.py`, flags | **NOT TESTED live** — flag OFF; sandbox code exists |
| MP-S5 / MP-CH-06 | AI workforce foundation | *(none)* | **NOT IMPLEMENTED** |
| MP-WS-04 | Job intelligence / discovery | `job_discovery`, scrapers | **PASS WITH LIMITATIONS** — matching test failed; PG matrix blocked |
| MP-WS-06 | Applications & career | prep/exec/resumes | **FAIL** — resume plan-limit regressions |
| W0-05 | Live Postgres validation | `docker-compose.dev.yml` | **PASS** — daemon up; PG `:5435` / Redis `:6380`; safety+migration matrix green |
| OD-01 | Real payment providers | Razorpay/Stripe | **NOT CONFIGURED** (`PAYMENT_PROVIDER=null`) |
| Product | Candidate job search/match/apply | jobs, ranker, apply services | **PASS WITH LIMITATIONS** — unit coverage; live apply not exercised against real boards |
| Product | Auto account creation | signup playbooks | **PASS WITH LIMITATIONS** — unit playbook tests; no live signup E2E |
| Marketing | 10 AI workers | Landing / plan docs | **NOT IMPLEMENTED** |
| Security | No unauthorized live submit | destination flags / adapters | **FAIL risk** — defaults enable live path locally; OpenAPI exposed in development |
| Privacy | Candidate isolation | `test_isolation.py` | **FAIL** — `test_resumes_are_private` KeyError |
| Ops | Celery beat isolation | `worker.py` | **PASS WITH LIMITATIONS** — import OK; isolated Redis healthy on `:6380` (worker ping optional) |
