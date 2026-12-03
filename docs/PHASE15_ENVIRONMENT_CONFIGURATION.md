# Phase 15 — Environment configuration

Production, staging, automated tests, and local development use the same `Settings` class in `backend/app/core/config.py`. The active mode is `APP_ENV`.

| Mode | Database | Startup probe | Feature flags |
| --- | --- | --- | --- |
| `development` | Local SQLite from `.env` | Not called | Default false |
| `test` | In-memory SQLite in pytest | Not called | Tests may enable a flag on the process under test |
| `staging` | Must be a separate PostgreSQL database | Treated as production only when `APP_ENV=production` | Must stay false until a later accepted phase |
| `production` | PostgreSQL only | `assert_production_runtime()` | Must stay false |

`APP_ENV=production` refuses to construct settings when any of these are true:

- `SECRET_KEY` or `JWT_SECRET` shorter than 32 characters.
- `DATABASE_URL` is SQLite.
- `PAYMENT_PROVIDER` is `null` or incomplete.
- `COOKIE_SECURE` is false.
- Rate-limit storage is the in-process memory URL.
- Trusted proxy list is empty, `*`, or `0.0.0.0/0`.
- CORS is empty, contains `*`, or contains an origin that is not `https://`.
- `REDIS_URL` is empty or a memory URL.
- `DATABASE_ECHO` is true.

The process then calls `assert_production_runtime()` from the FastAPI lifespan. That probe runs `SELECT 1` and refuses startup when the database is unreachable, Redis is not configured, or the encryption secret is shorter than 32 characters. Development and pytest do not call this probe, so the local SQLite application still starts.

`GET /api/admin/operations/diagnostics` requires an authenticated platform administrator. `configuration_health()` returns environment name, booleans, and flag states. It does not return secret values, database URLs, or ciphertext. `malware_scanning_operational` is false because no scanner daemon was proven in this phase.

No production secret was added to the repository. The development encryption key was not rotated.
