# MP-S5 — Implementation report (phases 04–12 + vertical)

**Date:** 2026-12-08  
**Branch tip (local, no VCS ops this session):** `feature/mp-s5-workforce-1.3.0`  
**VERSION:** `1.2.27` (unchanged)  
**Alembic head:** **`0076`**

## 1. Migration certification

| Check | Result |
| --- | --- |
| Fresh base → 0075 | **PASS** (`migration_0075_cert.txt`) |
| Downgrade 0075 → 0074 | **PASS** |
| Re-upgrade 0074 → 0075 | **PASS** |
| 0075 → 0076 → 0075 → 0076 | **PASS** (`0076_CERT_OK`) |
| Disposable DB only | `applyxainew_test` @ `127.0.0.1:5435` |
| `applyxainew_dev` | Still **empty** (0 relations) — not stamped |

## 2. Local DB initialization

`applyxainew_dev` remains empty and untouched. No blind stamps. No candidate data deleted.

## 3. Eleven-worker registry

Exactly 11 stable keys; idempotent `ensure_registry`; API gated by `ENABLE_AI_WORKFORCE`.  
Workers are **not** labeled CERTIFIED — statuses are FUNCTIONAL / PARTIALLY_IMPLEMENTED / (handlers exist for vertical).

## 4. Provider gateway (MP-S5.06)

`backend/app/services/ai_workforce_provider.py`

- Modes: MOCK / TEST / LIVE  
- Structured request/response + schema validation  
- Budget reservations; monthly budget **0** blocks LIVE  
- LIVE never returns mock success; fails clearly when flagged  
- Non-billable mock accounting via `ai_provider_usage`

## 5–7. Task engine, dependencies, recovery (MP-S5.07–09)

`backend/app/services/ai_workforce_engine.py`

- States: CREATED → … → COMPLETED/FAILED/BLOCKED/CANCELLED/EXPIRED (+ WAITING_*, RETRY_SCHEDULED)  
- Legal transitions enforced  
- Idempotent create; leases + fencing; stale worker rejection  
- Cycle / cross-candidate dependency rejection  
- QC failure propagates BLOCKED to dependents  
- Lease expiry recovery + retry promotion  
- Schedules remain disabled by default

## 8. Candidate memory (MP-S5.10)

`ai_workforce_memory.py` + tables `ai_candidate_goals`, `ai_candidate_memory`  
Provenance kinds; AI cannot write `verified_fact`.

## 9–10. Career Manager / Analyst (MP-S5.11–12)

`ai_workforce_career.py` — Analyst is sole AI writer on primary conversation; Manager materializes validated mock plans into tasks.

## 11. First vertical mock workflow

`ai_workforce_vertical.py` — objective → plan → profile → fixture discovery → rank → QC → mock account (approval+OTP handoff) → resume/letter → QC → application approval → mock submit → mail classify → Analyst verified report.

Account creation does **not** auto-authorize application submission (separate approval).

## 12. Services reused / distinguished

| Real reuse | Mock external (explicit) |
| --- | --- |
| User/profile records | Fixture job discovery/ranker |
| Registry + PG/Redis isolation patterns | Mock portal registration / OTP |
| Existing fail-closed flags | Mock application confirmation |

## 13. Files created/modified (high level)

- Models: `ai_workforce.py` expanded  
- Migrations: `0075` (prior), **`0076`** engine  
- Services: provider, engine, memory, qc, account, career, vertical  
- API: `/api/ai/goals`, run-mock-vertical, approve, memory  
- Tests: `test_ai_workforce_engine.py`  
- Evidence: `docs/mp-s5/evidence/*`

## 14–16. Tests

| Pack | Result |
| --- | --- |
| Workforce engine + registry + migrations + containment | **28 passed** (`engine_vertical_tests.txt`) |
| Failed | **0** |
| Skipped (this pack) | **0** |

### Baseline browser skip (documented)

`docs/mp-s5/evidence/SKIPPED_BROWSER_TEST.md` — conditional `E2E_EMAIL` / auth storage gate; not a product defect.

## 17. Security findings (this wave)

- Workforce ON does not unlock live signup/submit/email/payments (containment tests).  
- Cross-candidate deps rejected.  
- Secrets/OTP values not stored in attempt evidence.  
- Live provider path blocked at budget=0.

## 18. Tracker

See updated `05_PHASED_TRACKER.md`.

## 19. Remaining blockers

- Rich semantic QC (MP-S5.22) beyond vertical gates  
- Full specialist adapters to production discovery/ranker/resume AI (partial fixtures today)  
- Candidate/admin UI dashboards (23–26)  
- Paid provider activation (D5/D6 deferred)  
- Live portals (D6 deferred)  
- No source-control ops performed this session (per directive)

## 20. Next phases

MP-S5.13–22 deepen specialists + portal matrix; 23–26 UI; 27 entitlements; 29–32 certification packs.
