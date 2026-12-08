# Production deploy checklist — scoped 1.2.27

Use only after Forms A–E are signed (Form F = DEFER unless enabling paid checkout).

1. Copy `.env.production.example` → host `.env`; fill secrets; keep monetization flags **false**
2. Provision dedicated Postgres + Redis (not ApplyX AI Pro)
3. `alembic upgrade head` → revision **0074**
4. Start API + Celery workers; confirm startup validation PASS
5. Smoke: login, resume upload (free=1), jobs browse, mock interview
6. Confirm checkout returns disabled / unavailable while Form F deferred
7. Confirm live board apply / signup automation refuse (fail-closed)
8. DNS / TLS / CORS match `CORS_ORIGINS`
9. Do **not** market AI workforce; landing already excludes it

Rollback: redeploy previous tag; `alembic` downgrade only with DB backup.
