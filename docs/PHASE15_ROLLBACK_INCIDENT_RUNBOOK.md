# Phase 15 — Rollback and incident runbook

No rollback was executed against a live system.

## Application rollback

1. Stop the API and Celery so they stop taking new work.
2. Deploy the previous application build with the same environment. Do not point it at SQLite.
3. If the new revision only added columns that the previous build ignores, leave the database at the newer revision.
4. Downgrade Alembic only on a disposable copy first. Migration `0040` is not a SQLite rollback path. Never downgrade the development database `storage/applyxai.db`.

## Emergency shutdown

1. Stop the browser worker first so it cannot navigate.
2. Stop Celery beat so recovery and discovery tasks are not dispatched.
3. Stop the API.
4. Leave PostgreSQL and the private file volume running so evidence is preserved.
5. Confirm the six feature flags in the environment are false before any restart.

## Worker drain

Set `PLAYWRIGHT_RUNTIME_ENABLED=false` and `BROWSER_WORKERS_ENABLED=false`, then restart workers. `claim_next` returns no work. In-flight work after navigation must remain `outcome_uncertain` until a person reconciles it. Do not mark it `submitted`.

## Credential compromise

1. Revoke application sessions.
2. Put the suspected secret into `FERNET_PREVIOUS_SECRETS` only long enough to re-encrypt, then set a new `SECRET_KEY` from the secrets manager.
3. Do not log the old or new secret.
4. Destination credentials stay candidate-scoped. A compromised application key can decrypt them until rotation finishes. Treat that as a credential reset for affected candidates.

## Database failure

The API must fail the production startup probe or return health failure. Do not fail over to SQLite. Restore from the last verified dump into a new database, then move the application URL. Do not restore over the only remaining copy until the copy is verified.

## Browser worker compromise

Stop the worker, keep the execution row, and record uncertainty if navigation had started. Do not launch a replacement against an external employer site. The local mock is the only authorized destination.

## Escalation

Stop, preserve logs and the database, and wait for the operator who owns production access. This phase does not grant that access.
