# Phase 16.3 — Regression report

| Command | Result | Exit |
| --- | --- | --- |
| `.\venv\Scripts\python.exe -m pytest backend/tests -q --tb=line` | 736 passed, 2 skipped. Collected 738. | 0 |
| `npm run typecheck` then `npm run build` in `frontend` | Typecheck passed. Vite built in 2.13s. Chunk-size warning only. | 0 |
| `docker compose -f docker-compose.staging.yml config --quiet` | Passed inside `test_rendered_compose_config_hides_secret_values_and_internal_ports`. | 0 |
| `docker version` | Client 29.9.2. Server version empty. Engine pipe absent. | 1 |

Skips, both because `TEST_POSTGRES_URL` was unset:

- `backend/tests/test_migrations.py` PostgreSQL migration
- `backend/tests/test_statement_timeout.py` PostgreSQL statement timeout

Those were **NOT RUN**. Workstation PostgreSQL was not used as staging. Developer Redis was not used. No disposable cluster was started.

The new tests cover secret rejection, URL encoding, separate database and Redis secrets, root-uid refusal, worker health exit codes, shell scripts without password arguments, gitignore of `deploy/secrets/*`, and the redacted Compose render. Authentication, CSRF, cookies, tenant rules, uploads, and the execution orchestrator were not modified. Their existing tests are inside the 736.

Image build, container uid, live health, upload permissions, worker restart, and broker interruption were **NOT RUN**.
