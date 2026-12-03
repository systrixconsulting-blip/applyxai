# Multi-tenant existing system audit

**Project:** ApplyX AI  
**Phase:** 0 — Existing repository and database audit  
**Date:** 2026-12-01  
**Status:** Audit complete. No schema, API, or UI implementation was made in this phase.  
**Scope:** Institute tenancy, `/admin/institutes`, authentication, candidate data, deployment. Domain management as specified does not exist and was not built here.

This audit is limited to the ApplyX AI tree at `c:\xampp\htdocs\applyxainew`. It does not inspect Applyxaipro, Apply Pro, or CareerNexa.ai.

---

## 1. Executive finding

ApplyX AI already has one institute registry and one campus workspace. An institute is a row in `institutes`, identified by a UUID. Access is decided by the logged-in user (super-admin flag, institute membership, or staff assignment), not by the request hostname.

There is no institute domain table, no slug, no ApplyX AI subdomain, no custom-domain verification, no per-institute branding, no hostname tenant resolver, and no PostgreSQL row-level security.

Production nginx serves only `applyxai.com` and `www.applyxai.com`. Local UI is `http://127.0.0.1:5173` with `/api` proxied to one API origin. Cookies are host-only and are not partitioned by institute.

**Do not add a second Institute Management page or a second `institutes` table.** Extend `frontend/src/pages/admin/Orgs.tsx` (`AdminInstitutesPage`, `AdminInstitutePage`) and `backend/app/api/admin.py` institute routes.

---

## 2. What already works

| Capability | Evidence |
|---|---|
| Super Admin institute list, create, edit, status, password reset, login-as | `GET/POST/PUT /api/admin/institutes`, `POST .../status`, `.../password`, `.../login-as` in `backend/app/api/admin.py` (router prefix `/admin`, global `require_admin`) |
| UI at `/admin/institutes` and `/admin/institutes/:id` | `frontend/src/App.tsx`; nav in `frontend/src/layouts/AppShell.tsx` |
| Institute statuses `pending`, `active`, `suspended`, `closed` | `InstituteStatus` in `backend/app/models/enums.py` |
| Campus admin + staff membership | `institute_members` (`admin` / `staff`) |
| Student seats, invites, assignments | `institute_seats`, `institute_assignments`, `institute_invites` |
| Campus subscription, payments, partner commission | `admin_detail()` in `backend/app/services/institute_service.py` |
| Institute self-service API | `backend/app/api/institute.py` prefix `/institute`, `require_institute_member` |
| Partner enrollment of institutes | `/partner/institutes`, `backend/app/api/partner.py` |
| Admin audit rows for institute create/update/status/password/login-as | `admin_service._audit` → `admin_actions` |
| Internal agents are platform staff, not institute users | `staff_members`, `staff_candidate_assignments`; `staff_service.assert_candidate_assignment` |
| Candidate cross-user isolation tests | `backend/tests/test_isolation.py` (user-scoped, not hostname-scoped) |
| Institute API tests | `backend/tests/test_institute_partner.py` |
| Frontend institute list tests | `frontend/src/pages/admin/Admin.test.tsx` |
| Cookie session: HttpOnly access/refresh, CSRF cookie + middleware | `backend/app/core/cookies.py`, `CSRFMiddleware` in `backend/app/main.py` |
| HTTPS for the apex domain only | `scripts/nginx/applyxai.conf` (Let's Encrypt for `applyxai.com`) |

Creating an institute (`create_by_admin` → `register`) stores name, email, contact, phone, type, GSTIN, PAN, status, optional partner, source, and a JSON `settings` blob. It creates one `User` and one `InstituteMember` with role `admin`. It does not generate a hostname.

Default settings (`institute_service.DEFAULT_SETTINGS`) are timezone, invite emails, low-seat threshold, invite expiry, and invite note. They are not visual branding.

---

## 3. Existing Institute Management UI

Single module. File: `frontend/src/pages/admin/Orgs.tsx`.

| Export | Route | Behaviour |
|---|---|---|
| `AdminInstitutesPage` | `/admin/institutes` | Search, status filter, pagination, create dialog, view / edit / disable |
| `AdminInstitutePage` | `/admin/institutes/:id` | Approve, suspend, close, reactivate, log in as, reset password |

Detail page sections that already exist (cards, not a tab strip):

1. Overview stats (students, seats, plan, login).
2. Campus profile (contact, phone, GSTIN, PAN).
3. Subscription and seat inventory.
4. Login account.
5. Partner attribution.
6. Invite settings (read-only display of `settings`).
7. Students (latest assignments returned by the API, capped at 50 in `admin_detail`).
8. Open invitations.
9. Staff (`members`).
10. Payments, commissions, and related billing blocks further down the same page.

API client: `admin.institutes`, `admin.institute`, `createInstitute`, `updateInstitute`, `setInstituteStatus`, `setInstitutePassword`, `instituteLoginAs` in `frontend/src/services/endpoints.ts`.

There is a separate institute **workspace** for campus users at `/institute/*` (`frontend/src/pages/institute/Pages.tsx`). That is the tenant admin portal, not a second registry. Partner institute list is `/partner/institutes`. Outreach “institutes” under admin outreach are sales leads (`institute_leads`), not tenant records.

---

## 4. Database (inspected, not migrated)

Alembic head in tree: `20261107_0041_monetization_catalogue_staff.py` (revision `0041`). Institute tables were introduced in `20261009_0019_institute_partner.py` (revision `0019`).

### `institutes`

Columns: `id` (UUID PK), `name`, `email` (indexed, not unique), `contact_name`, `phone`, `institute_type`, `gstin`, `pan_number`, `status`, `partner_id` (FK `partners.id` ON DELETE SET NULL), `source`, `claimed_by_user_id` (FK `users.id` ON DELETE SET NULL), `settings` (JSON/JSONB), `created_at`, `updated_at`.

No `slug`. No hostname. No branding columns.

### Related tables (reuse; do not duplicate)

| Table | Tenant link | Delete behaviour |
|---|---|---|
| `institute_members` | `institute_id` FK | CASCADE from institute; unique `(institute_id, user_id)` |
| `institute_seats` | `institute_id` FK | CASCADE |
| `institute_assignments` | `institute_id` FK | CASCADE — deleting an institute deletes assignments |
| `institute_invites` | via assignment | CASCADE |
| `subscriptions.institute_id` | optional FK | used for campus plans |
| `partner_attributions` | `institute_id` | CASCADE (partner model) |
| `partner_commissions.institute_id` | optional | set in partner model |
| `institute_scrape_jobs.owner_institute_id` | optional | SET NULL (migration `0040`) |
| `institute_leads.owner_institute_id` | optional | SET NULL |

### What is not in the schema

No `institute_domains`, verification challenges, verification attempts, SSL certificate rows, or domain history. No `tenant_branding` or `tenant_settings` table. Settings live in `institutes.settings` JSON. No RLS policies were found in models or migrations. No composite tenant foreign keys on candidate tables.

### Candidate data model (important for later isolation design)

Candidates are global `users` rows (`email` unique). Profiles, resumes, applications, jobs, automation, notifications, and files hang off `user_id`, not `institute_id`.

An institute sees a candidate only through `institute_assignments.student_user_id`. Resume files use a server-generated path under storage (`Resume.storage_path`), not an institute prefix.

PostgreSQL is the intended server database (`docker-compose.yml`, Postgres 16). Application code also supports SQLite for local/tests (`backend/app/core/config.py` comment on `storage/applyxai.db`). Later RLS must be PostgreSQL-specific and must not be the only check on SQLite test runs.

Redis in compose is the Celery broker and rate-limit store. It is not a tenant routing cache.

---

## 5. Authentication and authorization

| Check | Where | Trust boundary |
|---|---|---|
| Session | Cookie `applyxai_access` JWT, `token_version` | User id in the token. No tenant id. |
| Super Admin | `User.is_admin` via `require_admin` | All `/api/admin/*` including every institute |
| Institute user | `membership_for()` | Latest active membership for that user (`order_by created_at desc limit 1`) |
| Institute admin-only actions | `require_admin_member` | Role `admin` on that membership |
| Suspended / pending campus | `require_active` on mutating institute operations | Status must be `active` |
| Internal agent | `require_staff_member` + `assert_candidate_assignment` | Assignment is to a **user**, not to an institute |
| Partner | `require_partner` | Own referrals and enrollments |

`membership_for` does not read the Host header. A user who is a member of two institutes is bound to the newest membership only. Unique constraint is per pair, not one membership per user, so multi-membership is allowed by the schema.

Cookies (`set_session_cookies`): `HttpOnly` on access and refresh, `SameSite=Lax`, `Secure` when `APP_ENV=production` or `COOKIE_SECURE=true`. No `Domain` attribute, so the browser scopes them to the current host. CSRF cookie is not HttpOnly and is path `/`. Login-as replaces the browser session with the institute admin session on the same host (`institute_login_as`).

Password reset and email verification are global user flows (`TokenPurpose` on `auth_tokens`), not institute-scoped.

CORS default: `http://localhost:5173,http://127.0.0.1:5173`. There is no trusted-host or `X-Forwarded-Host` allowlist in application code. `client_ip` documents uvicorn `--proxy-headers` and reads `request.client.host`. Nginx sets `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto` for `/api/`.

---

## 6. Domain, DNS, SSL, branding

| Requirement in the product brief | Current code |
|---|---|
| Generated `*.applyxai.com` subdomain | Absent |
| Custom apex and extra subdomains | Absent |
| Simultaneous access, no auto-redirect between them | N/A — only one public site |
| Primary domain designation | Absent |
| DNS TXT verification | Absent |
| Per-domain SSL status | Absent. Apex cert is static nginx + certbot |
| Unknown host fails closed | Nginx `server_name` is only `applyxai.com` and `www.applyxai.com`. The API does not resolve a tenant from Host |
| Per-institute logo, colours, portal copy | Absent. Branding is platform CMS (`platform_settings` / `DEFAULT_CMS["branding"]`) |
| HSTS | `scripts/nginx/applyxai-security-headers.conf` sends `Strict-Transport-Security` with `includeSubDomains` on the apex vhost |

`www.applyxai.com` is permanently redirected to `https://applyxai.com`. That redirect is platform-canonical, not an institute-domain redirect. Do not copy that pattern onto institute aliases.

Local development: Vite on `127.0.0.1:5173` proxies `/api` to `APPLYXAI_API_URL` (default `http://127.0.0.1:8010`) with `changeOrigin: true`. One origin. No wildcard DNS.

---

## 7. API inventory (institute-related, existing)

All admin routes are under `/api/admin` and require an admin session.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/admin/institutes` | Paged list, optional `q`, `status` |
| POST | `/api/admin/institutes` | Create institute and admin user |
| GET | `/api/admin/institutes/{id}` | `admin_detail` bundle |
| PUT | `/api/admin/institutes/{id}` | Update profile fields |
| POST | `/api/admin/institutes/{id}/status` | Set `InstituteStatus` |
| POST | `/api/admin/institutes/{id}/password` | Reset campus admin password |
| POST | `/api/admin/institutes/{id}/login-as` | Start campus admin session |

Campus routes under `/api/institute`: `me`, `dashboard`, `students`, `students/{assignment_id}`, invite, release, suspend, invitations, seats, plans, subscription, checkout, reports, profile, settings.

No `/domains` routes exist.

Audit log list for super admin: `GET /api/admin/audit-log` (`admin_actions`). It is platform-wide, not filterable by institute id. `details` is free-form JSON. Institute events today do not store a dedicated `institute_id` column.

---

## 8. Security gaps relative to the domain brief

These are gaps against the requested multi-tenant domain design. They are not claims that current single-origin campus flows are unauthenticated.

1. **No hostname allowlist.** Any host that reaches the app receives the same application. Tenant is never derived from a verified domain row.
2. **No database RLS.** Isolation is query filters in services. A missed `institute_id` or `user_id` predicate is an application bug, not a database denial.
3. **Candidate rows are not tenant-owned.** Two institutes cannot both “own” the same email. Institute access is an assignment overlay on a global user. Documents, AI context, automation, and files follow `user_id`.
4. **`membership_for` is not hostname-aware and picks one membership** if several exist.
5. **Staff assignment is per candidate user**, not per institute. An agent with an assignment can read that candidate from the staff API regardless of which campus invited them.
6. **Admin institute GET is correctly behind `require_admin`.** There is no object-level domain ACL because domains do not exist.
7. **Login-as shares the single-host cookie jar** with the super admin. Acceptable on one origin; unsafe to reuse unchanged across unrelated custom domains.
8. **HSTS `includeSubDomains`** on `applyxai.com` will force HTTPS for any future `*.applyxai.com` name after the browser has seen the apex. Wildcard or per-host certificates must exist before those names are advertised.
9. **Nginx will not route arbitrary customer domains** until `server_name`, TLS, and proxy headers are designed. Application code cannot mark a custom domain production-active by itself.
10. **Institute delete cascades assignments.** Domain removal must not reuse institute CASCADE. Domain rows, when added, need `ON DELETE` that cannot delete `institutes` or `users`.

Existing controls to keep: `require_admin` on the admin router, CSRF middleware, HttpOnly session cookies, host-only cookie scope (no parent `Domain`), staff assignment checks, institute status checks, and `admin_actions` for privileged writes.

---

## 9. Reuse, extend, or add

| Item | Decision |
|---|---|
| `/admin/institutes` and `AdminInstitutePage` | **Reuse.** Add a Domains section on the existing detail page. |
| `institutes` and membership/seat/assignment tables | **Reuse.** Do not create a parallel tenant table. |
| `institutes.settings` JSON | **Keep** for invite operations. Do not overload it with hostnames or secrets. |
| `admin_actions` | **Extend usage** for domain events, or add a domain history table if institute-scoped history is required. Do not store verification tokens in `details`. |
| `InstituteStatus` | **Reuse** for campus lifecycle. Domain verification/SSL/routing need their own states. |
| Platform CMS branding | **Leave as platform identity.** Per-institute branding is new. |
| `require_institute_member` | **Extend later** with server-resolved tenant context. Do not accept a client `institute_id` as identity. |
| Nginx + certbot for `applyxai.com` | **Keep** for the platform apex. Custom domains need a separate adapter and runbook. |
| New domain, challenge, SSL, and history tables | **Add** after architecture sign-off. They do not exist. |
| Hostname resolver middleware | **Add.** Nothing to extend. |
| DNS TXT and ACME clients | **Add** behind adapters. No provider client exists for institute domains. |

---

## 10. Tests that exist and tests that do not

Present:

- `backend/tests/test_institute_partner.py` — create, approve, dashboard, invite, seats, partner attribution, admin impersonation audit.
- `frontend/src/pages/admin/Admin.test.tsx` — institute list and create against mocked `/api/admin/institutes`.
- `backend/tests/test_isolation.py` — cross-user data access, not cross-host.

Absent: hostname normalization, duplicate domain rejection, TXT verification, primary-domain uniqueness, alias retention, unknown/suspended/unverified host fail-closed, cross-tenant HTTP with two institutes’ domains, cookie isolation across custom domains, migration upgrade/rollback for domain tables.

---

## 11. Deployment dependencies already in repo

| Layer | Current state |
|---|---|
| App | FastAPI `backend/app/main.py`, SPA `frontend/` |
| DB | Postgres 16 in `docker-compose.yml`; Alembic through `0041` |
| Queue | Celery worker + Redis |
| Edge | `scripts/nginx/applyxai.conf` — apex and www only; HTTP→HTTPS on those names; ACME webroot for `applyxai.com` |
| Files | Local `./storage` volume, not per-tenant object storage |
| Secrets | Env vars (`SECRET_KEY`, `JWT_SECRET`). No domain-provider secret slot |

Code readiness, DNS readiness, certificate readiness, and production routing readiness are separate. Today only the platform apex is described as HTTPS-terminated.

---

## 12. Exact change locations for a later phase (not done)

| Concern | File |
|---|---|
| Domain HTTP API | `backend/app/api/admin.py` (new routes beside existing institute routes) plus a service module; optional restricted request route on `backend/app/api/institute.py` |
| Models | `backend/app/models/institute.py` or a new model module registered in `backend/app/models/__init__.py` |
| Migration | New Alembic revision with `down_revision = "0041"` |
| Resolver | New dependency used by `get_current_user` / institute deps; must not trust body `institute_id` |
| Admin UI | `AdminInstitutePage` in `frontend/src/pages/admin/Orgs.tsx`; client methods in `frontend/src/services/endpoints.ts`; types in `frontend/src/types.ts` |
| Edge docs | `scripts/nginx/applyxai.conf` is apex-only; wildcard and custom-host config is operational, not implied by this audit |
| Tests | `backend/tests/test_institute_partner.py` patterns and `frontend/src/pages/admin/Admin.test.tsx` |

---

## 13. Phase 0 conclusion

The institute product is a **single-origin campus workspace** with solid admin CRUD, membership, seats, and billing. It is **not** a hostname multi-tenant platform.

Next document, after review of this audit: `MULTI_TENANT_TARGET_ARCHITECTURE.md`. No migration and no domain UI until that architecture is accepted.

**Project status for this module:** AUDITING (Phase 0 delivered; Phases 1–9 not started).
