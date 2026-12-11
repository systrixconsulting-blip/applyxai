# ApplyX AI 1.2.27 — final local release manifest

**Date:** 2026-12-08  
**VERSION:** `1.2.27` (locked — no bump)  
**Alembic head:** `0081`  
**Python lock:** `requirements.lock`  
**Remote push:** **NOT AUTHORIZED** unless owner approves  

## Scope of this engineering lock

- Fail-closed external actions + monetization flags  
- Governance / release scope / pending inventory aligned  
- OD-17 transactional outbox + OD-18 suppression + staged CRM map scaffold  
- Candidate nav, partner/institute honesty, workforce MOCK UX, Vitest coverage  
- `agent/VERSION.txt` aligned to `1.2.27`  
- `requirements.lock` captured from project venv  

## Safety posture (unchanged fail-closed)

| Control | State |
| --- | --- |
| Monetization catalogue / checkout v2 | OFF |
| `ALLOW_LIVE_EXTERNAL_ACTIONS` | OFF |
| `JOB_SIGNUP_AUTOMATION_ENABLED` | OFF |
| Destination / Playwright live | OFF |
| Hosted deploy / remote push | NOT AUTHORIZED without owner |

## Remaining after lock

1. Owner Forms A–F (Form F DEFER allowed if monetization stays off)  
2. Third-party API keys / credits / mail host / ACME as needed  
3. Production Postgres + Redis provisioning  
4. Optional VERSION bump to `1.3.0` — separate owner authorization  

## Distribution

`dist/ApplyXAI-1.2.27-complete.zip` — complete source tree excluding secrets, venv, node_modules, storage, and build outputs.
