# Phase 1 regression test report

**Date:** 2026-11-07  
**Repository:** `socialapp` @ `d2f6d08c10c18213483b24e3ab7d46775bfbffc0`  
**Session:** **Gate closure** (2026-11-07; supersedes prior counts where noted).

---

## Environment

| Item | Value |
|------|--------|
| Python | `python` 3.12 (`python -m pytest` from repo root) |
| Frontend | `frontend/` — npm scripts |
| PostgreSQL | **Not available** — `TEST_POSTGRES_URL` unset |

---

## Backend (formal review session)

**Command:**

```text
python -m pytest backend/tests/test_monetization_phase1.py backend/tests/test_billing_api.py backend/tests/test_gst_service.py backend/tests/test_gst_settings_api.py backend/tests/test_institute_partner.py backend/tests/test_razorpay_util.py backend/tests/test_isolation.py backend/tests/test_tailored_resume_limits.py -q
```

| Exit code | Passed | Failed | Skipped |
|-----------|--------|--------|---------|
| **0** | **72** | **0** | **0** |

| File | Tests (approx.) |
|------|-----------------|
| `test_monetization_phase1.py` | 11 |
| `test_billing_api.py` | 17 |
| `test_gst_service.py` + `test_gst_settings_api.py` | 10 |
| `test_institute_partner.py` | 22 |
| `test_razorpay_util.py` | 2 |
| `test_isolation.py` | 5 |
| `test_tailored_resume_limits.py` | 5 (usage limits) |

**Not run this session:** Full `backend/tests` tree (66 files), `test_live_interview.py`, worker beat, e2e.

### Migration test

**Command:**

```text
python -m pytest backend/tests/test_migrations.py::test_upgrade_matches_models_then_downgrade_cleans_up -k sqlite -v
```

| Exit code | Result |
|-----------|--------|
| **1** | **FAILED** |

**Diagnosis:** Alembic log ends at `Running upgrade 0039 -> 0040` (`20261024_0040_leftovers_closeout.py`). Failure is SQLite DDL limitation on **0040** (add column/FK on existing tables). **Revision 0041 is not applied** in this test path. Dev database applied **0041** incrementally separately (`alembic current` → 0041).

**PostgreSQL variant:** **NOT RUN** (skipped).

---

## Frontend (formal review session)

| Command | Exit | Result |
|---------|------|--------|
| `npm run typecheck` | 0 | Pass |
| `npm test -- --run` | 1 | **147 passed**, **1 failed** |
| `npm run build` | 0 | Pass |

### Vitest failure (unchanged)

| Test | Classification |
|------|----------------|
| `components.test.tsx` › `LoginPage` › offers a new verification link… | **Unrelated** to monetization — `getByLabelText("Password")` vs nested span label; **pre-existing** |

**Monetization UI vitest:** No dedicated catalogue/internal route test files executed.

---

## Claim boundaries

- **Does not claim** full backend CI parity or full vitest green.
- **Does claim** agreed Phase 1 + billing + GST + institute/partner + isolation + usage-limit slice **green**.
- Phase 1 acceptance uses **PARTIAL** for vitest and **FAIL/NOT RUN** for migration matrix per [`PHASE_1_CLOSEOUT.md`](./PHASE_1_CLOSEOUT.md) §3A.
