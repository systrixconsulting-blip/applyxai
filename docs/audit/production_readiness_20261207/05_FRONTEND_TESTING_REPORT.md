# Frontend testing report — PR-20261207

## Command

```text
cd frontend
npm test -- --run
```

Evidence: `_vitest.txt`

## Results (actual)

| Metric | Value |
|--------|------:|
| Test files | **4 failed \| 43 passed (47)** |
| Tests | **8 failed \| 236 passed (244)** |
| Duration | ~71.9s |

## Failed tests

1. `HomeDashboard.test.tsx` — renders dashboard heading when stats load  
2. `HomeDashboard.test.tsx` — shows mock interview stats when sessions exist  
3. `LiveInterviewFlow.test.tsx` — checks audio and starts interview when token is…  
4. `Admin.test.tsx` — edits a plan's price…  
5. `Admin.test.tsx` — lists campus plans under institutes…  
6. `Admin.test.tsx` — queues bulk HR profiling…  
7. `Institute.test.tsx` — adds a student with details and a password… (timeout)  
8. `Institute.test.tsx` — shows recorded placements and live… (`getByText("2 applications submitted")`)

## Route inventory testing

Static inventory of `App.tsx` routes was completed (Phase 1). **Browser Playwright e2e was NOT executed** in this audit — do not claim UI journeys PASS beyond Vitest unit coverage.

## Responsive / a11y / console

**NOT TESTED** with real browsers in this audit (no Playwright run, no device matrix screenshots).
