# MP5-R05 — Infrastructure recovery certification

**Date:** 2026-12-08 (final acceptance gate)

## A. Integration / engine fencing pack (preserved)

**Pack:** `backend/tests/test_ai_workforce_closure.py` (+ dual-system / engine packs)

| Case | Result |
| --- | --- |
| Expired task leases → recover | PASS |
| Stale worker completion (fencing mismatch) | PASS (`STALE_WORKER`) |
| Duplicate queue completion rejected | PASS |
| Concurrent ledger claims across modes | PASS (`DUPLICATE_EXTERNAL_ACTION`) |
| Emergency workforce suspension | PASS — blocks workforce dispatch |
| STANDARD services during suspension | PASS — still authorized |
| Operating mode change preserves workflows/docs | PASS |
| Ambiguous external auto-retry | Not implemented — `needs_reconcile` path retained; **no automatic ambiguous retry** |

## B. Process-level recovery against isolated PostgreSQL

**Pack:** `backend/tests/test_mp5_process_recovery.py`  
**Target:** `applyxainew_test` only (`APPLYX_ALLOW_ENV_DATABASE=1` + `TEST_POSTGRES_URL`)  
**Evidence:** `evidence/process_recovery_pack.txt`  
**Result:** **9 passed / 0 failed**

| # | Case | Result |
| --- | --- | --- |
| 1 | Worker process termination during execution | PASS |
| 2 | Worker restart + promote_retries + reclaim | PASS |
| 5/6 | Scheduler/backend helper restart | PASS |
| 7 | Duplicate queue delivery rejected | PASS |
| 8 | Expired task lease recovery | PASS |
| 9 | Stale worker completion rejection | PASS |
| 10 | Mode change during active execution | PASS |
| 11 | Emergency workforce suspension | PASS |
| 12 | Ambiguous external (`needs_reconcile`) blocks retry | PASS |

## C. Container / process infrastructure drills

**Script:** `scripts/mp_s5_process_recovery_infra.py`  
**Evidence:** `evidence/process_recovery_infra.json`  
**Result:** **PASS** (3/3)

| Case | Recovery time | Result |
| --- | --- | --- |
| Redis interrupt + restore | ~3.2 s | PASS — container restored; API healthy |
| PostgreSQL interrupt + restore | ~8.1 s | PASS — `pg_isready` + API health restored; data preserved |
| Backend available after infra bounce | ~8 ms health | PASS |

Verified: persisted task recovery paths remain available; ambiguous external actions are never auto-retried; STANDARD authorization remains available when infrastructure permits.

## Classification

**DONE** for local process-level recovery certification (pytest pack + Redis/PG bounce drills) in addition to preserved in-process fencing/ledger packs.  
Not a multi-region / hosted chaos certification.
