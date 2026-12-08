# Release rollback runbook — ApplyX AI 1.2.27

Use when staging or production acceptance fails after deploying this release package.

## Principles

- Prefer application rollback to the previous known-good tag/commit before schema downgrades.
- Never destroy the pre-deploy backup to “save space” during an incident.
- Do not enable monetization or live external actions as part of recovery.

## Application rollback

1. Stop API and Celery workers.  
2. Redeploy previous release artifact / git tag.  
3. Restore previous frontend static build.  
4. Start workers/API; confirm health.  
5. Re-run login + isolation smoke.

## Database rollback

1. If migrations `0053`–`0074` were applied and the prior app cannot run on the new schema:  
   - Restore the **pre-upgrade** `pg_dump` onto a recovered database (preferred), **or**  
   - Run tested `alembic downgrade` steps only if ops has verified each reverse migration.  
2. Point `DATABASE_URL` at the restored instance.  
3. Confirm `alembic current` matches the restored app’s expected head.

## Config rollback

1. Restore previous `.env` from the sealed secrets store.  
2. Confirm flags remain fail-closed:  
   - `ENABLE_MONETIZATION_*=false`  
   - `ALLOW_LIVE_EXTERNAL_ACTIONS=false`  
   - destination / Playwright / signup flags false  
3. Restart processes.

## Communication

- Record incident time, failed check, rollback commit/tag, and backup ID.  
- Production re-attempt requires refreshed staging acceptance and Forms still in force.
