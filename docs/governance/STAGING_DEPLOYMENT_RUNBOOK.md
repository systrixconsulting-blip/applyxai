# Staging-first deployment runbook — ApplyX AI 1.2.27

**Do not execute hosted deployment without owner authorization (Forms A–E; Form F = DEFER for restricted release).**

## 1. Host requirements

- Linux or Windows Server with Docker or native Python 3.12+
- Nginx (or equivalent) TLS terminator
- Outbound SMTP if email is required for staging
- Dedicated host/account — not shared with ApplyX AI Pro

## 2. PostgreSQL and Redis

- Dedicated PostgreSQL 15+ database for ApplyX AI staging
- Dedicated Redis instance (or DB index isolation)
- Confirm connectivity before migrations

## 3. Environment secrets

- Copy `.env.production.example` → staging `.env`
- Replace all `CHANGE_ME` values; never commit the filled file
- Keep monetization and live-automation flags **false** for restricted release
- `APP_ENV=production` is required for production Settings validation even on staging hosts that mirror prod; alternatively use a dedicated staging hostname with the same fail-closed flags

## 4. Database backup

- Take a full logical dump (`pg_dump`) before any Alembic upgrade
- Store off-host with retention label `pre-1.2.27-staging`

## 5. Migration preflight

- Confirm local/repo Alembic head is **0074**
- Review revisions `0053`–`0074` for destructive ops
- Ensure app code matching those migrations is the build being deployed

## 6. Alembic upgrade to 0074

```text
alembic upgrade head
alembic current   # expect 0074
```

## 7. API startup

- Start uvicorn/gunicorn workers against the staging `.env`
- Confirm startup log: production runtime validation passes
- Confirm `/api/docs` and `/api/openapi.json` are unavailable when `APP_ENV=production`

## 8. Worker startup

- Start Celery worker + beat (or project-equivalent)
- Confirm Redis broker connectivity
- Confirm no live apply/signup jobs enqueue successfully while flags are off

## 9. Frontend deployment

- Build frontend production bundle (`npm run build`)
- Serve static assets behind HTTPS
- Point API base URL at staging API

## 10. HTTPS and reverse proxy

- Terminate TLS at Nginx/Caddy
- Forward only trusted proxy IPs into `TRUSTED_PROXY_IPS`
- Align `CORS_ORIGINS` with staging HTTPS origins

## 11. Health checks

- Process up (API + workers)
- `SELECT 1` against Postgres
- Redis PING
- Configuration health: monetization off, live submission off

## 12. Authenticated browser smoke

- Login renders; valid login reaches dashboard
- Session survives refresh
- Logout clears session
- Mock-destination application shell only (no live apply)

Reference evidence pattern: `docs/audit/production_remediation_20261207/evidence/r2_browser_def018_closure.txt` (14/14)

## 13. Candidate isolation verification

- Two candidate accounts cannot read each other’s resumes/applications
- Run isolation suite or staging manual dual-account check

## 14. External action containment

- Live LinkedIn/Naukri/Facebook/ATS submit refuses
- Job signup automation refuses
- Playwright live runtime remains off

## 15. Monetization-off verification

- Catalogue checkout/order endpoints refuse or stay disabled
- `PAYMENT_PROVIDER=null` only while monetization flags false
- `PAYMENT_DEV_INSTANT_CHECKOUT=false`

## 16. Monitoring and alerting

- Process monitors for API/workers
- Disk/DB/Redis alerts
- Error log aggregation

## 17. Backup schedule

- Daily Postgres dump minimum on staging
- Pre-change dumps before flag flips or further migrations

## 18. Rollback

- Follow `RELEASE_ROLLBACK_RUNBOOK.md`
- Do not leave half-applied migrations without documented recovery

## Exit criteria for staging acceptance

Owner/ops records: staging smoke PASS, isolation PASS, containment PASS, monetization-off PASS, then may authorize production deploy under signed Forms.
