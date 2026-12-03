# Phase 16.1 — Environment and secret readiness

`.env.example` remains the development template. `deploy/staging.env.example` is the staging and production-shaped template. Placeholders use the `REPLACE_` prefix or `example.invalid`. No live secret was copied.

`APP_ENV` has no staging value. A staging host sets `APP_ENV=production` so the existing fail-closed checks run: PostgreSQL, Redis, 32-character signing secrets, explicit `https://` CORS, secure cookies, a non-null payment provider, and a non-wildcard proxy list.

| Variable | Purpose | Scope | Secret | If missing in production |
| --- | --- | --- | --- | --- |
| `APP_ENV` | development, test, or production | All | No | Defaults to development |
| `SECRET_KEY`, `JWT_SECRET` | Sessions and Fernet | All | Yes | Startup refused under 32 characters |
| `FERNET_PREVIOUS_SECRETS` | Decrypt older ciphertext | Rotation | Yes | Old ciphertext does not decrypt |
| `DATABASE_URL` | SQLAlchemy URL | All | Yes | Development uses SQLite. Production refuses SQLite |
| `DATABASE_STATEMENT_TIMEOUT_MS` | PostgreSQL statement timeout | All | No | Default 30000. `0` disables it |
| `REDIS_URL`, `RATE_LIMIT_STORAGE_URL` | Broker and rate limits | All | Yes if the URL has a password | Production refuses a memory URL |
| `CORS_ORIGINS` | Cookie origins | All | No | Production requires explicit `https://` origins |
| `TRUSTED_PROXY_IPS` | Forwarded client address | All | No | Production rejects `*` and `0.0.0.0/0` |
| `COOKIE_SECURE` | Session cookie flag | All | No | Forced on in production when unset |
| `PAYMENT_*` | Billing | Production | Yes | `null` is refused |
| `SMTP_*` | Mail | Optional at boot | Yes | May be stored later in admin settings |
| `ALERT_WEBHOOK_URL` | Alert delivery | Optional | Yes | Local record only |
| `CLAMAV_HOST`, `CLAMAV_PORT`, `CLAMAV_SCAN_TIMEOUT_SEC` | Scanner | Optional | No | Empty host skips scanning |
| `JOB_DISCOVERY_ENABLED`, `BROWSER_WORKERS_ENABLED`, `TENANT_ENFORCEMENT`, `PLAYWRIGHT_RUNTIME_ENABLED`, `PLAYWRIGHT_SCREENSHOTS_ENABLED`, `DESTINATION_INTEGRATIONS_ENABLED` | Protected flags | All | No | Default false |
| `FIRECRAWL_API_KEY`, `ELEVENLABS_API_KEY`, `WHATSAPP_*`, `RAZORPAYX_*` | Optional providers | Optional | Yes | Feature stays inactive |

Development keeps `PAYMENT_PROVIDER=null`, HTTP CORS, and SQLite or a local Postgres URL. Do not point staging at `redis://localhost:6379/0` or at `storage/applyxai.db`.

Keys were not rotated.
