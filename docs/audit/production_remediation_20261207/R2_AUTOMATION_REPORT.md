# R2 automation / agent report (DEF-010)

## Implemented surface (this repo)

- Candidate automation API (start/stop/claim/events)
- Desktop agent pairing and run lifecycle
- Celery housekeeping including `discover_jobs` and `scheduled_brief_searches` (discovery remains flag-gated)
- Destination execution with fail-closed live gates (R0)

## Findings

- Failures under free-plan application quota=0 when tests started runs without metered entitlement.
- Not missing AI workforce workers (those remain unimplemented — out of R2 scope).
- Retest of `test_automation_api` + `test_agent_e2e` green after R0/R1 + entitlement fixtures.

## Safety

Direct API / worker / retry paths cannot enable live destinations while `DESTINATION_INTEGRATIONS_ENABLED` / `PLAYWRIGHT_RUNTIME_ENABLED` / `ALLOW_LIVE_EXTERNAL_ACTIONS` remain false.
