# Remediation baseline — 2026-12-07

| Field | Value |
| --- | --- |
| Repository | `d:\xampp\htdocs\applyxainew` (ApplyX AI, not ApplyX AI Pro) |
| Branch | `socialapp` (ahead 6 of `origin/socialapp`) |
| HEAD | `3763362a136824deefa8976cdaebd52a8ba922be` |
| VERSION | `1.2.27` |
| Alembic head (intended) | `0074` |
| Working tree | Dirty — preserved; no reset/discard |
| Audit reference | PR-20261207 / `docs/audit/production_readiness_20261207/` |
| Production decision | **NO-GO** (unchanged) |
| Dev API port | 8010 |
| Audit backend | 54 failed / 23 errors / 979 passed (1058 collected) |
| Audit frontend | 8 Vitest failures / 236 passed |
| AI workforce | NOT IMPLEMENTED |
| Docker / W0-05 | BLOCKED (pending owner) |

## Safety flags at remediation start (code defaults after R0)

| Flag | Default |
| --- | --- |
| `JOB_DISCOVERY_ENABLED` | `false` |
| `DESTINATION_INTEGRATIONS_ENABLED` | `false` |
| `PLAYWRIGHT_RUNTIME_ENABLED` | `false` |
| `JOB_SIGNUP_AUTOMATION_ENABLED` | `false` |
| `ALLOW_LIVE_EXTERNAL_ACTIONS` | `false` |
| `ENABLE_NAUKRI` | `false` |
| `ENABLE_MONETIZATION_CHECKOUT_V2` | `false` |
| `PAYMENT_DEV_INSTANT_CHECKOUT` | `false` |
