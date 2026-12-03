# Phase 2 gate evidence index

**Session:** 2026-11-07 gate closure  
**No secrets or credentials in this file.**

---

## Repository pointers

| Evidence | Location / command |
|----------|-------------------|
| Commit | `git rev-parse HEAD` → `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` |
| Branch | `git branch --show-current` → `socialapp` |
| Dirty count | `git status --short \| measure` → **105** lines |
| Alembic current | `cd backend; python -m alembic -c alembic.ini current` → **0041 (head)** |
| Phase 1 migration file | `backend/alembic/versions/20261107_0041_monetization_catalogue_staff.py` |
| Flags | `backend/app/core/config.py` lines 38–41 |

---

## Backend regression bundle

**Command:**

```text
python -m pytest backend/tests/test_monetization_phase1.py backend/tests/test_billing_api.py backend/tests/test_gst_service.py backend/tests/test_gst_settings_api.py backend/tests/test_institute_partner.py backend/tests/test_razorpay_util.py backend/tests/test_isolation.py backend/tests/test_tailored_resume_limits.py -q
```

| Exit | Passed | Failed |
|------|--------|--------|
| **0** | **72** | **0** |

| File | Tests (count) |
|------|----------------|
| `test_monetization_phase1.py` | 9 |
| `test_billing_api.py` | 17 |
| `test_gst_service.py` + `test_gst_settings_api.py` | 10 |
| `test_institute_partner.py` | 22 |
| `test_razorpay_util.py` | 2 |
| `test_isolation.py` | 5 |
| `test_tailored_resume_limits.py` | 5 |

---

## Migration test

**Command:**

```text
python -m pytest backend/tests/test_migrations.py::test_upgrade_matches_models_then_downgrade_cleans_up -k sqlite -v
```

| Exit | Outcome |
|------|---------|
| **1** | Fails during upgrade **0039 → 0040** (`20261024_0040_leftovers_closeout.py`); exception `NotImplementedError: No support for ALTER of constraints in SQLite dialect` |

**0041:** Not applied in this test path.

**PostgreSQL:** `TEST_POSTGRES_URL` **not present** — test variant **NOT RUN**.

---

## Frontend

| Command | Exit | Summary |
|---------|------|---------|
| `npm run typecheck` | 0 | Pass |
| `npm test -- --run` | 0 | 35 files; **152 passed** (after W0/W1 test fixes) |
| `npm test -- --run src/components/components.test.tsx -t "offers a new verification link"` | 1 | Same Password label failure |
| `npm run build` | 0 | Pass |

**Failure:** `src/components/components.test.tsx:88` — `getByLabelText("Password")`  
**Component:** `frontend/src/features/auth/LoginScreen.tsx` (~155–173)

---

## Code verification samples (read-only)

| Claim | File |
|-------|------|
| Candidate empty when flag off | `backend/app/api/catalogue.py`, `test_catalogue_flag_off_returns_empty` |
| Published price only | `backend/app/services/pricing_service.py`, `catalogue_service.list_candidate_catalogue` |
| Staff not admin | `test_admin_without_staff_cannot_use_staff_api` |
| No generic orders | Grep: no `class Order` / `order_items` in py/ts |

---

## Not run (scope / environment)

| Suite | Reason |
|-------|--------|
| Full `backend/tests` (66 files) | Time/runtime; not required for closure bundle |
| E2E Playwright | Not authorized / not run |
| Worker/beat matrix | Not run |
| Dedicated vitest for `/admin/catalogue`, `/internal` | No dedicated test files found |

---

## Approvals

| Document | Path |
|----------|------|
| Blank sign-off forms | [`PHASE_2_HUMAN_APPROVAL_PACKET.md`](./PHASE_2_HUMAN_APPROVAL_PACKET.md) |
| Gate verdict | [`PHASE_2_GATE_CLOSURE_REVIEW.md`](./PHASE_2_GATE_CLOSURE_REVIEW.md) |

**No approval PDFs/tickets found in repository.**
