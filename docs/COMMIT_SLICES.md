# Recommended git commit slices

**Date:** 2026-11-07  
**Branch:** `socialapp` @ `d2f6d08` baseline (dirty tree)  
**Owner decision required** — do not run destructive git commands without approval.

---

## Slice A — Program documentation

```text
git add docs/MASTER_PROJECT_PLAN.md docs/ApplyX_AI_Master_Project_Plan_v1.docx
git add docs/MASTER_PLAN_TRACEABILITY.md docs/BACKLOG.md docs/WAVE0_GOVERNANCE_HANDOFF.md
git add docs/COMMIT_SLICES.md docs/DIRTY_TREE_SNAPSHOT_20261107.txt
git add docs/README.md docs/MASTER_PLAN_IMPLEMENTATION_CHANGELOG.md
git add docs/monetization/
```

Purpose: master plan, gates, traceability, no application secrets.

---

## Slice B — Phase 1 monetization (backend)

```text
git add backend/alembic/versions/20261107_0041_*.py
git add backend/app/models/monetization.py backend/app/models/enums.py
git add backend/app/models/__init__.py
git add backend/app/services/catalogue_service.py backend/app/services/pricing_service.py
git add backend/app/services/pricing_admin_service.py backend/app/services/entitlement_service.py
git add backend/app/services/staff_service.py backend/app/services/workspace.py
git add backend/app/api/admin_catalogue.py backend/app/api/catalogue.py backend/app/api/staff.py
git add backend/app/api/admin_staff.py backend/app/api/deps.py
git add backend/app/schemas/monetization.py backend/app/schemas/auth.py
git add backend/app/core/config.py backend/app/main.py
git add backend/tests/test_monetization_phase1.py
```

Verify: `python -m pytest backend/tests/test_monetization_phase1.py backend/tests/test_billing_api.py -q`

---

## Slice C — Phase 1 monetization (frontend)

```text
git add frontend/src/pages/admin/Catalogue.tsx frontend/src/pages/admin/Staff.tsx
git add frontend/src/pages/app/Catalogue.tsx frontend/src/pages/internal/
git add frontend/src/auth/session.tsx frontend/src/types.ts frontend/src/App.tsx
git add frontend/src/layouts/AppShell.tsx frontend/src/services/endpoints.ts
git add frontend/src/features/auth/LoginScreen.tsx
git add frontend/src/auth/monetizationGuards.test.tsx
git add frontend/src/components/components.test.tsx
```

Verify: `npm run typecheck && npm test -- --run`

---

## Slice D — Unrelated / review separately

Paths outside A–C (deletes, outreach, desktop, etc.) — classify using `docs/DIRTY_TREE_SNAPSHOT_20261107.txt` before staging.

---

## After commit

1. Re-run [`monetization/PHASE_2_GATE_EVIDENCE_INDEX.md`](./monetization/PHASE_2_GATE_EVIDENCE_INDEX.md) bundle.  
2. Complete Form A in approval packet.  
3. Do **not** begin Phase 2 without Form F.
