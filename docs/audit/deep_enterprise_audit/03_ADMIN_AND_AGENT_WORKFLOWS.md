# 03 — Admin and internal agent workflows

**Audit method:** Code review + `test_admin_api.py`, outreach tests (CI), monetization staff tests. No live admin login on production.

---

## Surfaces

| Surface | Routes (frontend) | Backend |
|---------|-------------------|---------|
| Admin overview | `/admin/*` | `backend/app/api/admin.py` |
| Users, payments, subscriptions | `AdminUsersPage`, `AdminPaymentsPage` | admin list endpoints |
| Platform settings / CMS / AI keys | `AdminSystemPage` | `test_platform_settings.py` |
| Outreach CRM + WhatsApp | `AdminOutreach*` | `admin_outreach.py`, `test_outreach_api.py` (CI job) |
| Catalogue & staff (Phase 1) | `AdminCataloguePage`, `AdminStaffPage` | `admin_catalogue.py`, `admin_staff.py` |
| Internal agent | `/internal/*` | `internal_outreach.py` |

---

## Internal agent

- UI: `frontend/src/pages/internal/Pages.tsx`
- Guard: `RequireInternalAgent` (`workspace === "internal_agent"`)
- Capabilities: internal outreach views (shared patterns with admin outreach; scope limited by API)

**Gap:** No dedicated `test_internal_outreach.py` in the 168-pass bundle; coverage via outreach suite in CI when secrets/fixtures available.

---

## Admin audit trail

- Migration: `backend/alembic/versions/20261006_0008_admin_audit_log.py`
- Used for sensitive admin actions (verify callers in `admin.py` — extend in security pass)

---

## Issues

### AUDIT-DEEP-014 — Phase 1 staff UI not formally accepted

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `PHASE_2_GATE_CLOSURE_REVIEW.md` Gate 1 FAIL (no sign-off) |
| **File** | `frontend/src/pages/admin/Staff.tsx` |
| **Impact** | Staff RBAC in production DB may lag (migration 0040) |
| **Resolution** | Deploy 0041 + Forms A–E acceptance |

### AUDIT-DEEP-015 — Outreach depends on external keys

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `test_outreach_api.py::test_scrape_job_requires_firecrawl` |
| **File** | `backend/app/api/admin_outreach.py` |
| **Impact** | Scrape/automation features inactive without Firecrawl + attestation |
| **Resolution** | Document required keys in ops runbook; monitor quota |

### AUDIT-DEEP-016 — WhatsApp bridge / cloud dual path

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `config.py` WHATSAPP_* settings; tests for cloud + bridge |
| **Impact** | Misconfiguration can break outbound messaging |
| **Resolution** | Production env review (read-only showed dev defaults risk if APP_ENV wrong) |

---

## Verdict

Admin and outreach modules are **broad and test-backed in CI**, but **enterprise GO blocked** by governance, production config, and migration lag. Internal agent workflow **present**; **live verification not performed**.