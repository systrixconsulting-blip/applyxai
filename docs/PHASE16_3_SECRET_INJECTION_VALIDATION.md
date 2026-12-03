# Phase 16.3 — Secret injection validation

The application still reads `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, and `JWT_SECRET` from the environment. Staging does not add a second settings system. `backend/docker/staging_entrypoint.py` reads files under `/run/secrets` and exports those variables before `exec`.

Compose no longer interpolates passwords. Redis `requirepass` is written to `/tmp/redis.conf` with umask `077`. The Redis process argument is the config path. The health check uses `REDISCLI_AUTH` inside the script, not `-a` in Compose. Postgres receives `POSTGRES_PASSWORD` from its entrypoint environment, not from a Compose argument.

Required files are listed in `deploy/secrets/README.md`. They are gitignored. `deploy/staging.env.example` no longer contains password fields, and Compose does not load an env file.

Unit tests, without printing secret values, show:

- A missing file raises `staging secret file is missing`.
- Empty values, `REPLACE_` prefixes, `applyxai`, and the two development signing secrets are refused.
- A space or other character outside `A-Za-z0-9_./:+@=-` is refused.
- Signing keys shorter than 32 characters are refused.
- The database password and the Redis password must differ.
- `/`, `:`, and `@` are percent-encoded in `DATABASE_URL` and `REDIS_URL`.
- The raw `POSTGRES_PASSWORD` and `REDIS_PASSWORD` names are not exported to the application.

`docker compose -f docker-compose.staging.yml config --quiet` exited 0 with temporary secret files present. The rendered JSON was checked in-process and did not contain those file contents. The files were deleted afterward. A container start that receives the variables was **NOT RUN**.

Host file mode `0600` cannot be verified on this Windows workstation. The README states that mode for the Unix host.
