# R2 release reproducibility

## Categories (do not auto-commit)

| Category | Notes |
| --- | --- |
| Pre-existing dirty tree | Large feature/worktree ahead of `3763362` (migrations 0053–0074, four-partials, UI, etc.) |
| R0/R1 remediation | Fail-closed config, external_actions, isolation/resume fixes |
| R2 remediation | Ranker disclaimer, Vitest/UI alignment, Alert warning, Preparation queue queryFn, Playwright thread isolation, CatalogueJob fields |
| Generated evidence | `docs/audit/production_remediation_20261207/**` |
| Unrelated / do not stage blindly | Local logs (`backend-uvicorn*.log`), `frontend/vite-5173.log`, agent stores |

## Proposed commit breakdown (owner approval required)

1. `fix(security): fail-closed external action defaults and gates` (R0)
2. `fix(plans): free-tier single resume library quota` (R1/R2)
3. `test: align Vitest with dashboard/admin/institute UI` (R2)
4. `fix(ranker): honest learned-match disclaimer` (R2)
5. `fix(playwright): isolate sync API from asyncio loop in tests` (R2)
6. `docs(audit): production remediation PR-20261207 evidence pack`

Do **not** bump VERSION without an approved release decision.
