# 02 — Authentication and RBAC

**Scope:** Login, sessions, CSRF, JWT, roles, staff RBAC, 2FA.  
**Live UI testing:** Not performed (no production test accounts used). **Automated tests** used instead.

---

## Architecture (evidence)

| Mechanism | Location |
|-----------|----------|
| Cookie session + CSRF | `backend/app/core/csrf.py`, `CSRFMiddleware` in `main.py` |
| JWT access tokens | `backend/app/core/security.py`; tests in `backend/tests/test_security.py` |
| Password hashing | Argon2id (`test_security.py`) |
| Rate limiting | `RateLimiter`; login limits in auth routes |
| Role gates (API) | `backend/app/api/deps.py` — `require_admin`, `require_staff_member`, `require_institute_member` |
| Role gates (UI) | `frontend/src/auth/session.tsx` — `RequireAdmin`, `RequireInstitute`, `RequireInternalAgent`, etc. |
| Workspaces | `User.workspace` drives routing (`homeFor()` in `session.tsx`) |
| Staff monetization RBAC | `StaffRole` enums in `backend/app/models/enums.py`; `admin_staff.py`, `staff.py` |

---

## Roles covered

| Role | API enforcement | UI guard | Automated tests |
|------|-----------------|----------|-----------------|
| Super Admin (`is_admin`) | `require_admin` | `RequireAdmin` | `test_admin_api.py`, `test_platform_settings.py` (in full CI) |
| Candidate (`workspace` app) | `get_current_user` | `RequireAuth` + `RequireOnboarded` | `test_auth_api.py`, `test_isolation.py` |
| Institute | `require_institute_member` | `RequireInstitute` | `test_institute_partner.py` |
| Partner | partner deps | `RequirePartner` | `test_institute_partner.py` |
| Internal agent | internal outreach routers | `RequireInternalAgent` | Partial via outreach/admin tests |
| Staff (monetization) | `require_staff_member` / permissions | Admin Staff UI `frontend/src/pages/admin/Staff.tsx` | `test_monetization_phase1.py` (11 tests) |

---

## Test results (local, `APP_ENV=test`)

| Module | Focus | Included in 168-pass bundle |
|--------|-------|----------------------------|
| `test_auth_api.py` | Register, login, logout, verification | Yes |
| `test_security.py` | JWT, Argon2, rate limit | Yes |
| `test_two_factor_api.py` | TOTP flow | **Not** in bundle; full `pytest backend/tests` reported failure without isolated env |
| `test_isolation.py` | Cross-user IDOR-style checks | Yes |
| `test_monetization_phase1.py` | Staff suspend/revoke | Yes |

---

## Issues

### AUDIT-DEEP-011 — Production cookie `Secure` flag ambiguity

| Field | Value |
|-------|--------|
| **Severity** | HIGH (when combined with AUDIT-DEEP-001) |
| **Evidence** | `cookie_secure` derives from `APP_ENV == "production"` (`config.py` L151–152) |
| **Impact** | Session cookies may not be marked Secure on live site while `APP_ENV=development` |
| **Resolution** | Set `APP_ENV=production` or explicit `COOKIE_SECURE=true` after HTTPS verified |

### AUDIT-DEEP-012 — UI admin guard is UX-only for some paths

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | Comment in `session.tsx` L125–126 |
| **Impact** | API remains authoritative; acceptable if all routes use deps |
| **Resolution** | Periodic audit of new routers for `Depends(require_admin)` |

### AUDIT-DEEP-013 — 2FA test instability in ad-hoc full suite

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `test_two_factor_api.py::test_totp_login_challenge_and_complete` failed in full `pytest backend/tests` without `APP_ENV=test` isolation |
| **Impact** | CI uses `APP_ENV=test` (`.github/workflows/ci.yml` L27) — **CI expected PASS**; local full-tree runs misleading |
| **Resolution** | Always set `APP_ENV=test` for backend tests; add CONTRIBUTING note |

---

## Session / logout

Auth API tests cover refresh rotation and logout clearing cookies (see `test_auth_api.py` — exercised in bundle). No destructive session revocation test on production.

---

## Verdict (auth slice)

**CONDITIONAL:** Core auth and candidate isolation are **well covered by tests**. **NO-GO** for enterprise until production env + cookie hardening (AUDIT-DEEP-001/011) and 2FA verified in staging with `APP_ENV=production`.