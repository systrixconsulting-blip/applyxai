# MP-S5 dual-system implementation report

**Date:** 2026-12-08  
**VERSION:** 1.2.27 (unchanged)  
**Alembic head:** `0077`  
**Source control:** none this session  

## Summary

Dual-system coexistence is implemented: **STANDARD / HYBRID / WORKFORCE**. Existing ApplyX AI paths remain available. Internal Agents assign modes. Shared ledger prevents duplicate portal registration and application submission. Specialists deepened beyond fixtures where existing services allow. Scheduling completed behind an OFF flag.

## Certification results

| Check | Result |
| --- | --- |
| Migration 0076 → 0077 → 0076 → 0077 (`applyxainew_test`) | **PASS** (`evidence/migration_0077_cert.txt`) |
| Focused workforce + dual-system + registry tests | **31 passed / 0 failed** (`evidence/dual_system_tests.txt`) |
| Baseline comparison retained | Backend 1087 / Frontend 244 (prior freeze) |
| Skipped browser test | Still documented in `evidence/SKIPPED_BROWSER_TEST.md` |
| `applyxainew_dev` | Remains empty / not stamped (no blind init) |

## Dual-system scenarios (D08)

| Scenario | Covered |
| --- | --- |
| A STANDARD default | YES |
| B WORKFORCE vertical | YES |
| C HYBRID selected workers | YES |
| D STANDARD → WORKFORCE | YES |
| E WORKFORCE → STANDARD cancels pending | YES |
| F/G duplicate portal + application ledger | YES |
| H unauthorized IA | YES |
| I consent decline | YES |
| J workforce fail / STANDARD ok | YES |
| K budget exhaustion | YES |
| L emergency suspension | YES |
| M stale config revision | YES |

## Files created / modified (high level)

**Created:** `ai_workforce_mode.py`, `ai_workforce_router.py`, `ai_workforce_ledger.py`, `ai_workforce_schedules.py`, `ai_workforce_specialists.py`, migration `0077`, `test_ai_workforce_dual_system.py`, UI `ServiceMode.tsx` / `Workforce.tsx`, docs `10_DUAL_SYSTEM_ADR.md`, this report.

**Modified:** `ai_workforce` models/`__init__`, engine, vertical, QC, registry, staff API/permissions, `ai_workforce` API, admin emergency suspend, frontend nav/routes/endpoints, tracker.

## Remaining blockers / next

- Live portal/email/paid providers remain intentionally disabled.
- Discovery / cover / application / mail still largely mock for external I/O (honest classifications).
- Full UI polish for admin workforce dashboard and browser E2E packs (29–32) pending.
- Do not initialize `applyxainew_dev` until owner confirms empty identity again for upgrade path.

## Honest worker board

See `05_PHASED_TRACKER.md` — no worker marked CERTIFIED from registry alone.
