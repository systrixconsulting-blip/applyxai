# API testing report — PR-20261207

## Scope executed

- Automated API coverage via backend pytest (auth, jobs, resumes, billing, monetization, destinations, marketplace, isolation).
- Live local smoke: `GET http://127.0.0.1:8010/api/health` → **200** (`env: development`).
- Live local: `GET /api/docs` → **200** (OpenAPI UI exposed in development).

## Not executed exhaustively

Per-endpoint matrix for every FastAPI route (success/invalid/authz/pagination/rate-limit/idempotency/concurrency) was **not** fully hand-exercised. Relying on existing pytest modules is incomplete for production certification.

## Findings

| Area | Status | Notes |
|------|--------|-------|
| Health | PASS (local) | development env |
| Auth/session APIs | PASS (pytest auth) | — |
| Jobs marketplace | PASS (pytest) | `test_jobs_marketplace.py` |
| Resume upload APIs | **FAIL** | PLAN_LIMIT 0 |
| Isolation APIs | **FAIL** | resume privacy KeyError |
| Orders checkout v2 | PASS WITH LIMITATIONS | Flag OFF paths tested |
| Destination approve LI/Naukri | PASS (updated expectations) | Live submit not exercised |
| Rate limiting | NOT TESTED under load | memory:// limiter in defaults |
| Idempotency | PARTIAL | covered in some execution/mock interview tests; several mock interview tests failed |

## Classification

**API layer: FAIL for production** until resume limit + isolation failures are resolved and a fuller OpenAPI-driven checklist is green under `APP_ENV=test`.
