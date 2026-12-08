# Production deploy checklist — scoped 1.2.27

Use only after Forms A–E are signed (Form F = DEFER unless enabling paid checkout).
**DEFER still requires a signature.** Prefer staging acceptance first (`STAGING_DEPLOYMENT_RUNBOOK.md`).

1. Copy `.env.production.example` → host `.env`; fill secrets; keep monetization flags **false**
2. Provision dedicated Postgres + Redis (not ApplyX AI Pro)
3. Take DB backup; then `alembic upgrade head` → revision **0074**
4. Start API + Celery workers; confirm startup validation PASS
5. Confirm OpenAPI/docs unavailable (`APP_ENV=production`)
6. Smoke: login, resume upload (free=1), jobs browse, mock interview
7. Confirm checkout disabled while Form F deferred (`PAYMENT_PROVIDER=null` OK only with monetization off)
8. Confirm live board apply / signup automation refuse (`ALLOW_LIVE_EXTERNAL_ACTIONS=false`)
9. DNS / TLS / CORS match `CORS_ORIGINS`
10. Do **not** market AI workforce; landing already excludes it

Rollback: `RELEASE_ROLLBACK_RUNBOOK.md`.
