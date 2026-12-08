# R2 change log

## Application

- `backend/app/services/job_ranker_service.py` — disclaimer includes “not a guarantee”
- `backend/tests/test_playwright_runtime.py` — always run Sync Playwright body on a worker thread
- `frontend/src/components/ui.tsx` — Alert `warning` tone
- `frontend/src/pages/internal/shared.tsx` — `usePreparationQueue` queryFn wrapper
- `frontend/src/services/endpoints.ts` — `CatalogueJob.platform` / `job_url`
- Institute unused import cleanup (`CreditCard`, `cx`)

## Tests

- HomeDashboard, LiveInterviewFlow, Admin (plans/bulk HR), Institute (placement/timeout)
- Portal allowlist / settings isolation (R0/R1 retained)

## Evidence

- `docs/audit/production_remediation_20261207/R2_*.md`
- `docs/audit/production_remediation_20261207/evidence/r2_*`
