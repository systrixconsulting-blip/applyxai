# Release Reproducibility Report (DEF-013)

**Status:** **FAIL / OPEN** until an approved commit plan is staged and VERSION/governance gates are handled  
**HEAD:** `3763362` on `socialapp` (ahead of origin by 6)  
**Working tree:** dirty — fingerprint `6ae120cc38562caf` (~391 porcelain lines)  
**VERSION:** `1.2.27` — **do not increment** without authorization  
**Actions not taken:** no `git add`, no commit, no push, no discard of owner changes

## Inventory classes

| Class | Observation |
| --- | --- |
| Owner / pre-existing product work | Large set of modified backend/frontend services (campus, portals, job brief, connect, finance, LinkedIn/Naukri destinations, marketing UI) already mixed into the dirty tree |
| Application source | Extensive `backend/app/**`, `frontend/src/**` modifications |
| Database migrations | Untracked Alembic `0053`–`0074` revision files present on disk |
| Test changes | Broad `backend/tests/**` + frontend Vitest/Playwright updates |
| Configuration / infra | `.env.example`, `docker-compose*.yml`, `backend/Dockerfile`, `docker/dev-postgres-init.sh`, browser-pool compose |
| Generated / local artifacts | `backend-uvicorn*.log`, `frontend/vite-5173.log`, `frontend/e2e/.auth/`, Playwright evidence under `docs/audit/**/evidence` |
| Audit evidence | Entire `docs/audit/production_readiness_20261207/` and `production_remediation_20261207/` trees untracked/new |
| Credentials risk | Do **not** commit `.env.dev`, live secrets, or `e2e/.auth` storage state; scrub logs before any packaging |
| Unrelated / accidental | Local log files and auth storage should stay untracked |

## Alembic 0053–0074

| Check | Result |
| --- | --- |
| Files present | `20261203_0053` … `20261207_0074` (22 revisions) |
| Chain | Linear `0052 → 0053 → … → 0074` via typed `revision: str = "00xx"` annotations |
| Intended head | **Single head `0074`** (ops evidence upgraded/downgraded through base) |
| Tracked in git? | **No** — revisions are currently **untracked**; release cannot be reproduced from clean `3763362` alone |
| Upgrade/downgrade | Documented PASS in `POSTGRES_MIGRATION_REPORT.md` / `evidence/r2_postgres_ops_cert.txt` (0074 downgrade bind-param repair retained) |
| Accidental edits | No additional heads observed in the 0053–0074 filename series; older historical multi-head noise in early IDs is outside this closure slice |

## Reproducibility verdict

A clean checkout of `3763362` **without** the dirty tree **cannot** reproduce the certified migration head, containment fixes, or browser packs. DEF-013 remains open pending the proposed commit breakdown in `PROPOSED_COMMIT_PLAN.md` and owner approval to stage.
