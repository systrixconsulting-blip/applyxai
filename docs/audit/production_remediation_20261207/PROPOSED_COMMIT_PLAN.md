# Proposed Commit Plan (DEF-013) — DO NOT EXECUTE WITHOUT APPROVAL

No commits, staging, push, or VERSION bump were performed in this closure.

## Suggested logical groups

### 1. Database migrations
- `backend/alembic/versions/20261203_0053_*.py` … `20261207_0074_*.py`
- Any migration-only helpers required for upgrade/downgrade
- **Exclude:** disposable dump/restore DB artifacts

### 2. Resume quota and entitlement repairs
- `backend/app/core/plans.py`, plan catalogue / entitlement grant paths
- Related API/service changes for free resumes=1, seats, mock/agent quotas
- Matching tests (`test_plans_api`, monetization, mock interview, agent fixtures)

### 3. External action safety containment
- `backend/app/core/external_actions.py`, destination adapters, browser pool allowlists
- Fail-closed flags / startup validation
- `test_external_actions_containment.py`, discovery hardening tests

### 4. Backend functional repairs
- Application execution/preparation, Playwright runtime child-process fix
- Job discovery/ranker/brief/logins/portals/connect/orders (feature slices as owner prefers further splits)
- Remaining backend tests introduced with those features

### 5. Frontend repairs
- Auth/login screens, candidate workspace shell, jobs/resumes/applications
- DEF-018 Playwright locator fixes + journey coverage
- **Product honesty** Landing copy (no fabricated stats / live-apply overclaims)

### 6. Infrastructure and runtime isolation
- `docker-compose.dev.yml`, `docker-compose.browser.yml`, `backend/Dockerfile`, `backend/docker/dev-postgres-init.sh`
- Redis/Celery isolation test support, `.env.example` documentation-only diffs
- **Do not commit:** `.env.dev`, passwords, local ports accidentally hardcoding secrets

### 7. Browser and security tests
- `frontend/e2e/*`, fixtures PDF, security-focused backend tests if not already in (3)/(4)
- Keep `frontend/e2e/.auth/` out of git (gitignore)

### 8. Marketing honesty
- Landing / FAQ / capability strip honesty edits (can merge with #5 if preferred)

### 9. Audit evidence and documentation
- `docs/audit/production_readiness_20261207/**` (historical preserve)
- `docs/audit/production_remediation_20261207/**` (authoritative)
- `docs/governance/FORMS_A_F_TEMPLATES.md`
- Large binary traces/screenshots: confirm retention policy before committing

## Owner decisions required before staging

1. Confirm which dirty paths are intentional product work vs local experiments.
2. Approve whether audit evidence binaries are committed or stored offline.
3. Confirm VERSION remains `1.2.27` for the first hygiene commit series.
4. Sign Form E (wave/commit packet) if governance requires it before landing commits.
