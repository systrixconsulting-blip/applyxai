# R3 Infrastructure Report — 2026-12-07

## Docker

| Check | Result |
|-------|--------|
| Docker server | 29.10.1 |
| Compose | 5.8.1 |
| `applyxainew-dev-postgres` | healthy `127.0.0.1:5435` |
| `applyxainew-dev-redis` | healthy `127.0.0.1:6380` PONG (auth) |

## Disposable test identity

| Item | Value |
|------|-------|
| `TEST_POSTGRES_URL` | `postgresql+psycopg://applyxainew_test:***@127.0.0.1:5435/applyxainew_test` |
| Confirmed DB | `applyxainew_test` / user `applyxainew_test` |
| Not used | development `applyxainew_dev`, production, ApplyX AI Pro |

## External action safety (process settings snapshot)

- `JOB_DISCOVERY_ENABLED=False`
- `DESTINATION_INTEGRATIONS_ENABLED=False`
- `PLAYWRIGHT_RUNTIME_ENABLED=False`
- `PAYMENT_PROVIDER=null`

## Evidence

- `_r2_infra_verify.txt`
- `evidence/r2_redis_worker_cert.txt` (17 PASS)
- `evidence/r2_postgres_ops_cert.txt` (ops PASS)
