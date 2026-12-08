# Infrastructure report

| Item | Status |
| --- | --- |
| Docker Desktop / Engine | **BLOCKED** (audit W0-05 / DEF-005) — owner must start Docker / enable virtualization |
| Isolated `TEST_POSTGRES_URL` | Not configured this wave |
| Isolated Redis | Not configured this wave |
| Alembic head | Intended `0074` (revisions present as untracked files in dirty tree) |
| Ports | Dev API **8010** — do not use ApplyX AI Pro ports/DBs |

Owner actions: start Docker Desktop; provision disposable Postgres + Redis for ApplyX AI only; set `TEST_POSTGRES_URL`.
