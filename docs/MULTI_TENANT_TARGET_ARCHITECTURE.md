# Multi-tenant target architecture

**Project:** ApplyX AI  
**Phase:** 1 — Architecture only  
**Date:** 2026-12-01  
**Status:** READY FOR ARCHITECTURE ACCEPTANCE. Not accepted. Not implemented.  
**Phase 1.1:** Decision closure recorded in §35. Acceptance still requires an explicit user approval.  
**Source of truth for the current system:** [`MULTI_TENANT_EXISTING_SYSTEM_AUDIT.md`](./MULTI_TENANT_EXISTING_SYSTEM_AUDIT.md)

This document designs a hostname-based multi-tenant platform on top of the existing institute workspace. It does not authorize migrations, models, routes, middleware, UI, authentication changes, or nginx edits. Diagrams describe the target, not running code.

ApplyX AI stays a separate product from Applyxaipro, Apply Pro, and CareerNexa.ai.

---

## 1. Executive summary

`institutes.id` remains the only tenant identity. One institute is one tenant. Domains are aliases of that row, not new institutes and not new databases.

Every institute gets one platform subdomain (`{slug}.applyxai.com`) and may add one or more customer apex names and customer subdomains. All verified, active, HTTPS-ready names resolve to the same institute. None of them redirect to each other. Exactly one non-removed domain is primary. Primary is the preferred URL for links and display. Aliases stay reachable.

The request hostname, after normalization and an exact allowlist lookup, selects the tenant. The client never supplies the tenant id that the server trusts. Membership, student assignment, and staff assignment are then checked against that tenant. A newer membership row must not win over the host.

Candidates stay global `users` (unique email, one credential). Institute access is an `institute_assignments` edge. Email uniqueness does not authorize a second campus. A person in two institutes has two assignments and two host-only sessions. Each host sees only the assignment for the resolved institute.

Internal agents stay `staff_members`. They are not `institute_members`. They use the platform host. Candidate access stays `staff_candidate_assignments` plus permission checks.

Cookies stay host-only (no `Domain` attribute). Super-admin login-as must stop overwriting the admin session on a shared host. The target is a one-time code redeemed on the target hostname, which sets that host’s cookies only.

PostgreSQL row-level security is a later hardening layer for tables that already carry `institute_id`. It is not the first implementation step, and it is not effective until transaction-local tenant settings and pool reset are proven. Candidate tables stay `user_id`-owned. Separate databases per institute are out of scope.

Production routing is three different edge cases: the apex (`applyxai.com` / `www`), the wildcard `*.applyxai.com` (one certificate, HSTS already includes subdomains), and customer names (per-host DNS and certificates). Application code cannot mark a custom domain production-active until the edge and a real certificate say so.

---

## 2. Existing architecture and constraints

Preserved as-is until a later accepted phase changes them:

| Piece | Keep |
|---|---|
| Tenant row | `institutes` |
| Membership | `institute_members` (`admin`, `staff`), unique `(institute_id, user_id)` |
| Seats and students | `institute_seats`, `institute_assignments`, `institute_invites` |
| Candidate identity | `users` and `user_id` on resumes, jobs, applications, automation, notifications, billing, agent devices |
| Internal agents | `staff_members`, `staff_candidate_assignments`, `staff_service.assert_candidate_assignment` |
| Super admin | `User.is_admin`, `require_admin` on the whole `/api/admin` router |
| Audit | `admin_actions` via `admin_service._audit` |
| Service | `backend/app/services/institute_service.py` |
| Admin UI | `AdminInstitutesPage` and `AdminInstitutePage` in `frontend/src/pages/admin/Orgs.tsx` |
| Cookies | Host-only, HttpOnly access/refresh, `SameSite=Lax`, CSRF cookie + `CSRFMiddleware` |
| Platform brand | CMS `branding` for ApplyX AI, not per campus |
| Invite settings | `institutes.settings` JSON (`timezone`, invite emails, thresholds). No hostnames and no secrets there |
| Migrations | Next revision follows Alembic `0041` |
| Edge today | `scripts/nginx/applyxai.conf` names only `applyxai.com` and `www.applyxai.com`. HSTS uses `includeSubDomains` |
| Local dev | Vite `127.0.0.1:5173` proxies `/api` to one API origin |

Constraints that shape the design:

- `membership_for()` currently chooses the newest active membership and ignores Host. That behaviour is incorrect once two hostnames exist. The target replaces it for tenant routes. Do not leave “newest row” as a fallback.
- There is no hostname column, slug, domain table, or resolver.
- Resume files already live at `STORAGE_DIR/resumes/<user_id>/<uuid>.<ext>`. Do not move them into per-institute trees as a cutover.
- Institute hard-delete is not the operating path (status `closed`). Domain removal must be a domain-row change only.
- SQLite is still a possible local/test database. RLS will not run there. Application checks stay mandatory.
- Redis is Celery and rate limits, not a tenant router.
- Enum values are stored as `VARCHAR(32)` (`str_enum`). Proposed status strings fit that length.

---

## 3. Target architecture

One FastAPI process and one Postgres database serve every institute. The edge presents a hostname. The app maps that hostname to at most one institute, then applies the existing user, membership, assignment, and staff checks.

Platform hosts (`applyxai.com`, `www.applyxai.com`, and a short reserved list such as `api`, `admin`, `app`, `www`, `mail`, `status`) are not institute tenants. Personal candidates, partners, super admins, and internal agents sign in there. Institute workspaces are served on that institute’s verified hosts. During rollout, a campus with a single membership may still open `/institute` on the platform host; the server binds that request to the membership it verifies, not to the newest row. Multiple memberships on the platform host require an explicit server-side institute choice. They never implicit-pick.

```mermaid
flowchart TB
  subgraph edge [Edge]
    Apex["applyxai.com and www"]
    Wild["*.applyxai.com"]
    Custom["Customer apex and subdomains"]
  end

  subgraph app [ApplyX AI application]
    Norm["Hostname normalizer"]
    Allow["Verified domain allowlist"]
    Ctx["Request tenant context"]
    Auth["Session and membership or assignment"]
    API["Existing institute and admin services"]
  end

  subgraph data [One database]
    Inst["institutes"]
    Dom["institute_domains"]
    Mem["institute_members"]
    Asg["institute_assignments"]
    Users["users and user-owned rows"]
  end

  Apex --> Norm
  Wild --> Norm
  Custom --> Norm
  Norm --> Allow
  Allow --> Ctx
  Ctx --> Auth
  Auth --> API
  Allow --> Dom
  Dom --> Inst
  Auth --> Mem
  Auth --> Asg
  Asg --> Users
  API --> Inst
```

No second registry. No per-institute database. No automatic canonical redirect.

---

## 4. Tenant identity and ownership

| Concept | Owner |
|---|---|
| Tenant | `institutes.id` |
| Platform subdomain label | New `institutes.slug`, unique, generated at create time from the name, collision-suffixed, reserved labels rejected |
| Domain alias | `institute_domains.institute_id` → `institutes.id` |
| Campus staff | `institute_members` |
| Campus student authorization | `institute_assignments` where `student_user_id` is set and status is `active` |
| Personal candidate | `users` with no requirement to belong to an institute |
| Internal agent | `staff_members` only |
| Super admin | `users.is_admin` on platform hosts |

Slug and hostname are not the tenant key. Renaming a slug does not create a new institute. Changing primary domain does not create a new institute.

`institutes.settings` stays the invite/operations document. Branding, domains, and verification tokens get their own tables.

---

## 5. Hostname normalization

Every lookup uses one function. Frontend checks are hints only.

Accept only a bare hostname:

- Trim, strip one trailing dot, lowercase.
- Convert IDNA (Unicode labels) to A-labels (punycode). Reject labels that cannot be encoded.
- Each label: 1–63 chars, LDH or punycode, no leading or trailing hyphen. Whole name ≤ 253 chars.
- Reject empty, schemes (`https://`), paths, ports, userinfo, query, fragments, spaces, underscores, and IP literals.
- Reject a leading `www` rewrite. `www.abccollege.edu.in` and `abccollege.edu.in` are different rows if both are registered. The platform `www` → apex redirect stays a platform-only nginx rule and is not a tenant rule.

Reserved and refused as institute domains:

- `applyxai.com`, `www.applyxai.com`
- Labels used by the platform: `api`, `admin`, `app`, `www`, `mail`, `smtp`, `ns`, `status`, `static`, `assets`, `cdn`, `auth`, `login`, `support`, `billing`, `partner`, `partners`, `internal`, `agent`, `wildcard`, `localhost`, and the zone apex itself
- Suffixes the platform does not delegate: `*.applyxai.com` names whose first label is reserved

Platform subdomains are a single label plus `applyxai.com`. Customer apex names must not be under `applyxai.com`. Customer subdomains are names with at least three labels that are not under `applyxai.com`.

Comparison and uniqueness use the normalized A-label form only.

---

## 6. Verified-domain registry

Logical table `institute_domains` (not created in this phase):

| Field | Role |
|---|---|
| `id` | UUID |
| `institute_id` | FK to `institutes.id` |
| `hostname` | Normalized hostname |
| `domain_type` | `platform_subdomain`, `custom_apex`, `custom_subdomain` |
| `verification_status` | See §20 |
| `routing_status` | See §20 |
| `ssl_status` | See §20 |
| `is_primary` | Preferred URL |
| `is_active` | Serving flag. False for suspended or not-yet-live names |
| `verified_at`, `activated_at`, `suspended_at`, `removed_at`, `reuse_after`, `released_at` | Lifecycle times. `reuse_after` is removal plus 30 days. `released_at` is set when the hold ends |
| `created_by`, `updated_by` | User ids |
| timestamps | Existing `TimestampMixin` convention |

Constraints:

- Partial unique index on `hostname` where `released_at` is null. Removal sets `removed_at` and `reuse_after` but leaves `released_at` null, so another institute cannot insert the name during the 30-day hold. A scheduled release, or an audited waiver, sets `released_at` on the old row. The next registration is a new row and does not copy verification.
- Partial unique index: one `is_primary` per `institute_id` where `removed_at` is null.
- Check: `is_primary` implies not removed, `is_active`, verification `verified` or `not_required`, routing `ready`, and SSL `active` or (`not_required` only outside production).
- Check: `platform_subdomain` rows use verification `not_required` (the platform owns the zone). Custom types must not use `not_required`.
- Check: production serving (`is_active` and routing `ready`) requires SSL `active`.
- FK `institute_id` **ON DELETE RESTRICT**. Closing an institute is a status change. Removing a domain deletes or soft-deletes only the domain row. Neither path deletes `users` or candidate rows.
- Index `(institute_id)` and unique hostname lookup.

An institute may have many rows. Serving resolution returns a row only when the institute status is `active`, `removed_at` is null, `is_active` is true, verification is `verified` or `not_required`, routing is `ready`, and SSL is `active` (or the non-production exception). Suspended, pending, failed, and unknown names fail closed.

Primary is a designation. Resolution does not substitute the primary hostname and does not emit a redirect.

---

## 7. Tenant-resolution dependency

Proposed dependency, used by institute routes and by any route that must be tenant-scoped. It is not implemented.

Order:

1. Read the hostname from the request’s Host as set by the trusted proxy (`$host` in nginx). Ignore `X-Forwarded-Host` unless the immediate peer is a configured trusted proxy **and** the value equals that same already-validated Host. A client-supplied forwarded host is never enough.
2. Normalize. On failure, platform error, no tenant.
3. If the name is a platform host, tenant context is **platform**. Do not look for an institute.
4. Else exact lookup in the serving set from §6. Miss, suspended, unverified, or inactive institute: fail closed (platform error page / 404 for APIs). Do not fall through to another institute or to the platform workspace.
5. Store `{kind: platform \| institute, institute_id, domain_id, hostname}` on the request. Downstream code reads this object. Body fields named `institute_id` are ignored for identity.

Cache: positive lookups may be cached in Redis for a short TTL. Key is the normalized hostname. Value is institute id, domain id, and the status tuple. Negative lookups may be cached even shorter. Any write that changes a domain, institute status, or primary flag deletes the keys for every hostname of that institute. Process-local caches, if used, must be per-hostname and invalidated the same way. Cache entries must not contain candidate payloads.

Public routes (login page, branding for the login screen) may load branding for a serving hostname before a session exists. They still fail closed for unknown hosts. They do not load candidate data.

---

## 8. Multi-institute membership resolution

`membership_for()` newest-row selection is retired for authorization.

Rules:

- On an institute host, load `institute_members` for `(resolved institute_id, user_id)` with `status = active` and institute status not `closed`. Zero rows → 403 for institute APIs. The user’s other memberships are irrelevant.
- On the platform host, institute APIs require a server-side `selected_institute_id` stored with the session. The client may submit a choice, and the server stores it only after an active `institute_members` row matches that id and that user. A body or query `institute_id` is never trusted on its own.
- A user with **one** eligible membership may have that id stored automatically. The row is still loaded and checked on every request.
- A user with **more than one** eligible membership gets no automatic choice. The newest `created_at` is not a selector. Institute APIs return a conflict until `selected_institute_id` is set to one of those memberships.
- On an institute hostname, the resolved institute is the only legal context. `selected_institute_id` must equal that institute id or the request is denied. Hostname and membership are both checked. A membership in a different institute does not apply.
- Suspended institutes fail `require_active` as they do today.
- A campus staff user on another institute’s host is a stranger to that host, even if they are an admin elsewhere.
- Super admins do not become members by visiting a campus host. Admin APIs stay on the platform host.

Student routes on a campus host use the assignment rule in §11, not membership, unless the user is also staff.

---

## 9. Authentication and session isolation

Keep the current cookie names and flags. Do not set `Domain`. Do not set `Domain=.applyxai.com`. A cookie on `abc.applyxai.com` must not be sent to `def.applyxai.com` or to `abccollege.edu.in`.

| Flow | Target behaviour |
|---|---|
| Login | Resolve host first. Platform host: existing personal, admin, partner, and staff login. Institute host: allow login only if the account has an active membership or an active student assignment for **that** institute. Same password as the global user. Wrong campus → generic failure, no indication of the other campus. |
| Session cookie | Set on the host that completed login. |
| Refresh | Existing refresh path, cookie host-only, `token_version` still revokes all hosts because the version is on the user. That is intentional for password change and disable. |
| Logout | Clears cookies for the current host only. Other hosts keep their cookies until expiry or `token_version` bump. |
| CSRF | Existing double-submit cookie and header, scoped to the host that set them. |
| Password reset request | Bind the stored token hash to `user_id` and the normalized hostname that requested it. The user must be allowed to use that host (platform personal user, or member/student of the resolved institute). |
| Password reset redeem | Same hostname as issuance. Sets cookies only on that host. |
| Invitations | Link uses the institute primary hostname once one is HTTPS-ready; until then, the platform host. Token remains the existing hashed invite token tied to the assignment. |
| Suspended domain or institute | Next request fails resolution or `require_active` even if a cookie is still present. |

Cross-domain single sign-on is not part of this design. A user who works in two institutes signs in twice, once per host.

---

## 10. Super Admin login-as redesign

Today `POST /api/admin/institutes/{id}/login-as` calls `set_session_cookies` on the response, replacing the browser session on whatever host served the admin UI. That is acceptable only while there is one origin. It must not be copied onto customer domains.

Target:

1. Super admin stays on the platform host. The admin cookie is never written onto a campus host by the admin response.
2. `login-as` creates a single-use server-side code (store only a hash), bound to admin id, target user id, institute id, and one serving hostname of that institute. TTL is minutes. Redeemed and expired codes fail.
3. The browser is sent to `https://{that hostname}/auth/impersonate` with the code. That host’s app redeems it, checks the domain still serves that institute, starts a normal session for the target user, and records `actor_admin_id` on the server session for audit and a visible banner.
4. Ending impersonation clears the campus-host cookies and returns the admin to the platform host, where the original admin session is still present.
5. `admin_actions` records issue and redeem. The raw code is not logged.

Until this exists, login-as remains a single-origin operation and must not be used to “hop” custom domains.

---

## 11. Candidate data ownership and institute assignment

**Decision.** Global identity, institute authorization.

- One `users` row per email. Credentials, `token_version`, and 2FA stay on that row.
- An institute may read or manage a candidate only through an `institute_assignments` row for that `institute_id` and `student_user_id` in an authorizing status (`active` for data access; invited states only for invite management).
- A second institute with the same person’s email has **no** access unless it has its own assignment. Shared email is not shared authorization.
- A candidate may hold two active assignments. Request on host A authorizes assignment A only. There is no merged campus view.
- Campus-created students already point at the inviting institute via `institute_assignments.institute_id`. That assignment is the campus relationship. Do not add a second tenant id on `users` as the source of authorization.
- Personal use on `applyxai.com` does not require an assignment.
- Cross-institute queries (institute A asking for a user id that is only assigned to B) return 404, not another tenant’s body.
- `active_assignment_for_user()` today orders by `accepted_at` descending and returns one row. That helper is not a tenant selector. Sponsorship and campus reads follow the resolved hostname or the explicit `selected_institute_id`, then the assignment for that institute only.

Files stay stored by `user_id`. The candidate may read their own files on a host they are allowed to log into. An institute does not receive those file bytes, resume documents, application answers, or portal credentials because an assignment exists. The permission model is §13.

This avoids splitting one person into two user accounts, and it avoids treating the database as institute-partitioned candidate storage that the current schema is not.

---

## 12. Internal Agent access and assignment enforcement

Internal agents remain central staff.

- Do not insert them into `institute_members`.
- Do not grant access because a hostname resolved.
- Staff APIs stay on platform hosts. An institute host does not expose `/api/staff` or admin routers. A cookie from the platform host is not sent to the customer domain anyway.
- `assert_candidate_assignment` remains the candidate gate, together with `require_staff_permission`.
- Optional later metadata: `staff_candidate_assignments` may record the institute id that was in context when the assignment was created. That column is audit context. It does not replace the candidate assignment and does not make the agent a campus user.
- Hostname spoofing cannot widen an agent’s assignment list.

---

## 13. Tenant-aware documents and file storage

Existing resume paths stay `resumes/<user_id>/...`.

**Permission model (required before any new document access).** Default deny for institute callers.

| Caller | May read | May not read |
|---|---|---|
| Candidate, own session, host they may use | Own resume files, applications, and documents | Another user’s files |
| Institute member of the resolved institute, active assignment for that student | Institute-scoped roster fields already required to operate a campus: assignment status, seat, invite note, name, email, phone, and aggregate application counts | Resume file bytes, stored resume JSON, application answers, portal credentials, automation screenshots, and documents. No “all files for this email” |
| Other institute, even with the same email on a different assignment | Nothing for this assignment | The same candidate’s files and the other campus’s assignment |
| Super admin on the platform host | Existing admin user views. `admin_service` already states admins do not see resume files or application answers | Resume files and payment secrets |
| Internal agent | Only what `staff_candidate_assignments` and the existing staff permission already allow | Institute membership, and any new document grant from this program |

`student_detail` already embeds `_candidate`, which returns resume **names**, recent applications, search config, and interview rows for the global user. That is existing behaviour, not a domain feature. This architecture does not widen it. A later change must narrow that institute response to the table above before any endpoint is added that returns document bytes. Until that permission exists in code, new institute document routes are out of scope.

New institute branding files, when built, go under `STORAGE_DIR/institutes/<institute_id>/branding/` with generated names, type and size checks, and no user-supplied paths. Authorization: public login-page assets only if the hostname serves that institute; other assets require membership in that institute or super admin on the platform host.

No object-storage multi-tenant bucket is in the repo today (local `STORAGE_DIR`). A future bucket must prefix keys with `institute_id` for branding and keep user files keyed by `user_id` with the same authorization rules. Private keys and verification tokens are not files in this tree.

---

## 14. Tenant-aware automation and browser sessions

`automation_jobs`, `automation_logs`, and `agent_devices` stay `user_id` rows. The desktop agent authenticates with a device bearer token, not a campus cookie (`get_current_device`).

Institute visibility of a student’s runs requires an active assignment to the resolved institute. Starting or stopping a run as a campus user requires that same check. The agent process is bound to the candidate user who paired it, not to a hostname. Pairing on a campus host still creates a device for that user. Another institute cannot list those devices without an assignment.

Do not put institute cookies into the automation browser profile. Job-board sessions are the candidate’s external sessions and stay on the desktop agent.

---

## 15. Tenant-isolated AI memory and execution context

The current models do not have a separate AI memory table. Interview sessions, prompts, and resume AI metadata are stored on user-owned rows (`mock_interview_sessions`, `live_interview_sessions`, resume JSON).

Target rule: any model context loaded for an institute caller is loaded by `student_user_id` only after the assignment check for the resolved institute. Context from another user is never concatenated. Logs and traces include institute id and user id, never another tenant’s prompt text in a shared unstructured bucket without that pair.

If a future memory store is added, its key is `(user_id, purpose)` and institute reads go through the assignment. Do not key memory only by hostname.

---

## 16. Tenant-aware notifications and email links

`notifications` stay per user. Campus-triggered mail uses the institute’s support identity only when that sender is verified later; until then it keeps the platform sender and must not spoof the customer domain.

Links:

- After a primary domain is `active` and SSL `active`, candidate-facing institute links use `https://{primary}`.
- Platform mail (personal accounts, admin, partner) stays on `https://applyxai.com`.
- Aliases are not rewritten to the primary inside the browser. Links may prefer the primary; the alias still serves if opened.
- No redirect from alias to primary.

---

## 17. Tenant-aware cache and background jobs

Celery tasks in `backend/app/worker.py` are process-wide. A worker must not keep a global “current institute”.

- Every tenant task argument includes `institute_id` and, when relevant, `domain_id`.
- The task reloads the row and re-checks status. It does not trust the enqueue-time snapshot for authorization.
- Context variables are set inside the task and cleared in `finally`.
- Scheduled jobs that scan all institutes iterate rows themselves and set context per row.
- Rate limits for DNS checks key on domain id and actor, not only on IP.
- Cache keys that hold tenant data include institute id or hostname. Domain mutations delete those keys.

Redis rate-limit and Celery brokers stay shared infrastructure. They must not store raw verification tokens.

---

## 18. Per-institute branding

New logical `institute_branding` row, one per institute (unique `institute_id`). Not `institutes.settings`.

Fields: display name, logo and favicon storage keys, primary/secondary/accent colours, login and registration text, support email and phone, privacy URL, terms URL, public website. Email sender identity stays unverified until a later sender-auth design; the column may exist empty.

All serving hostnames of the institute load this row. Unknown hosts do not.

Platform CMS still supplies ApplyX AI’s name on security and legal chrome that must stay platform-owned (cookie/session notices, super-admin UI, the apex marketing site). Campus branding does not replace those.

Colour values are validated as colours. URLs are `https` only. HTML text is sanitized the same way other rich text in the app is sanitized.

---

## 19. DNS TXT ownership verification

Custom apex and custom subdomain only. Platform subdomains skip TXT because ApplyX controls `applyxai.com`. They still need routing and TLS before `is_active`.

Challenge record (logical `domain_verification_challenges`):

- Name: `_applyxai-verification.{hostname}`
- Type: TXT
- Value shown to the operator: `applyxai-verification={token}`
- Token: cryptographic random (≥ 128 bits), single purpose, bound to domain id and institute id, expiry (for example 7 days), revocable.
- Persist only a hash of the token. The clear token is returned once on create to an authorized admin response. It is not written to `admin_actions`, application logs, or attempt rows.

Check:

- Resolver is a configured recursive resolver (not the customer’s DNS server as supplied by the client).
- Exact match on the expected name and value. CNAME-only proof is rejected.
- Timeout, NXDOMAIN, and mismatch increment attempts and leave status unverified.
- Expired or already-consumed challenges fail. A new check needs a new challenge.
- Attempts (logical `domain_verification_attempts`) store time, result code, resolver identity, and error class. No token.

Verified means ownership at that time. Activation still waits for routing and SSL. Reverification is a new challenge that can move a domain back to pending if policy demands it (ownership change). It does not delete the institute.

---

## 20. Domain lifecycle and state transitions

Verification: `not_required`, `pending`, `verification_pending`, `verified`, `expired`, `failed`, `revoked`.

Routing: `not_configured`, `pending`, `ready`, `failed`, `suspended`.

SSL: `not_required`, `pending`, `provisioning`, `active`, `renewal_pending`, `failed`, `expired`, `revoked`.

`not_required` verification is legal only for `platform_subdomain`. `not_required` SSL is legal only when `APP_ENV` is not `production` and an explicit dev flag is set. Production checkers reject both for customer names, and reject `not_required` SSL for platform names once the wildcard certificate gate is on.

```mermaid
stateDiagram-v2
  [*] --> Draft: add custom domain
  Draft --> VerificationPending: admin approves and issues TXT
  VerificationPending --> Verified: TXT exact match
  VerificationPending --> Failed: mismatch or timeout budget
  Failed --> VerificationPending: new challenge
  VerificationPending --> Expired: challenge expired
  Expired --> VerificationPending: new challenge
  Verified --> RoutingPending: edge config requested
  RoutingPending --> RoutingReady: allowlist contains host
  RoutingReady --> SslProvisioning: ACME started
  SslProvisioning --> SslActive: cert validated
  SslProvisioning --> SslFailed: provider error
  SslFailed --> SslProvisioning: retry
  SslActive --> Serving: is_active and institute active
  Serving --> Suspended: suspend domain
  Suspended --> Serving: reactivate if still verified and cert valid
  Serving --> Removed: remove domain row only
  Removed --> Cooldown: hostname reserved 30 days
  Cooldown --> VerificationPending: cooldown elapsed and fresh TXT required
  Draft --> Rejected: admin rejects
```

Platform subdomain path: create row as `not_required` verification → routing pending → ready when wildcard DNS and vhost exist → SSL `active` only after the wildcard certificate is observed → `is_active`. The first platform subdomain for a new institute becomes primary if the institute has none.

Activation (`is_active`) is refused unless verification, routing, and SSL gates pass. Setting primary is refused unless the target is already serving and belongs to the same institute. The transaction clears the previous primary flag and sets the new one. Other rows stay `is_active`. No redirect flag exists in this phase. A future redirect column would default to off.

Suspend sets routing `suspended` and `is_active` false. It does not delete challenges history or the institute. Remove sets `removed_at`, `is_active` false, and `reuse_after = removed_at + 30 days`. The hostname stays reserved for every institute until `reuse_after`. If the removed row was primary, the remaining serving platform subdomain becomes primary in the same transaction when one exists; otherwise the institute has no primary until another serving domain is designated. Candidate rows are untouched.

Reuse after the cooldown creates a **new** domain row. Custom names require a new TXT challenge. A previous `verified` state is not carried forward. The platform subdomain for the same institute is not “removed and reused” as a transfer; it stays that institute’s generated name.

Exceptional recovery, before 30 days: a super admin may waive the cooldown only with a mandatory reason, a `domain.cooldown_waive` audit row (`institute_id` set, no token), and confirmation that the name is not serving and is not on the edge allowlist. The waiver does not verify ownership and does not activate the domain. Custom names still need a new TXT proof and a new certificate check before `is_active`. There is no second-admin role in the current `is_admin` model; dual control is not invented here.

Institute `suspended` or `closed`: resolution fails closed for all of its domains even if domain rows are still `is_active`. Domain flags are not the only gate.

---

## 21. Wildcard subdomain infrastructure

Required before any `{slug}.applyxai.com` is marked serving:

1. DNS `A`/`AAAA` or `CNAME` for `*.applyxai.com` to the same edge as the apex. The provider must support a wildcard record. This is an operations task, not an app default.
2. A TLS certificate covering `*.applyxai.com` and `applyxai.com`, issued with DNS-01 (HTTP-01 cannot issue a wildcard).
3. An nginx (or successor) server block whose `server_name` is `.applyxai.com` or `*.applyxai.com`, using that certificate, proxying `/api` and the SPA with `Host $host`.
4. A default server that is **not** this wildcard, so unknown IPs do not become a tenant.
5. Reserved first labels never inserted into `institute_domains`.

HSTS on the apex already sends `includeSubDomains`. Browsers that have seen `applyxai.com` will require HTTPS on every subdomain. Do not advertise a slug until the wildcard certificate is installed. Do not add an HTTP-only subdomain vhost.

The app still allowlists each slug. The wildcard certificate is not proof that an arbitrary label is a tenant. `https://not-a-campus.applyxai.com` fails closed in the resolver.

Local development uses `{slug}.localhost` as the default campus hostname. Browsers resolve `*.localhost` to loopback. That is not public DNS and it is not a production trust rule.

| Topic | Development | Production |
|---|---|---|
| Names | `{slug}.localhost` only when `APP_ENV` is `development` or `test` and a dev flag is on | Real registrable names and `*.applyxai.com` only |
| DNS | No registrar. If a workstation does not resolve `*.localhost`, a hosts-file line is a local workaround and is never read by production | Provider wildcard and customer records via the DNS adapter |
| HTTPS | `ssl_status = not_required` is allowed. No claim of a real certificate | `not_required` is rejected. HSTS `includeSubDomains` stays in force |
| Cookies | Host-only, `SameSite=Lax`. `abc.localhost` does not send cookies to `def.localhost` or `localhost`. `Secure` stays off on plain HTTP in development | Host-only and `Secure` |
| Trust | The dev flag is absent from production settings. `*.localhost` is not inserted into the production allowlist | Edge allowlist and app registry, both required |

Tests call the same normalizer. They may use `a.localhost` and `b.localhost`. Passing those tests does not prove public DNS or TLS. The current Vite server is bound to `127.0.0.1:5173` and proxies `/api`; a later implementation can serve the SPA on `{slug}.localhost:5173` so the browser origin, and therefore the cookies, match the campus host. That server change is not part of this phase.

---

## 22. Custom-domain edge routing

Customer names are not covered by the wildcard certificate.

Target relationship:

| Name | DNS | Certificate | App context |
|---|---|---|---|
| `applyxai.com` | Existing A/AAAA | Existing apex cert | Platform. `www` 301 to apex stays |
| `*.applyxai.com` | Wildcard to the edge | Wildcard cert | Tenant only if the label is a serving platform subdomain |
| Customer apex or subdomain | Customer CNAME or A/AAAA to the edge **after** TXT verification | Per-host cert | Tenant only if the exact name is serving |

The edge allowlist is generated from serving (or SSL-provisioning) hostnames. A name not on the list hits `default_server`: static platform error, no proxy to FastAPI, no acceptance of a raw client Host as a tenant.

Recommended certificate path for customer names: HTTP-01 on port 80 at the edge after the name is on the allowlist and DNS points at the edge. The ownership TXT record is a separate record and is not a substitute for the certificate challenge.

`X-Forwarded-Host` is not the allowlist. Nginx overwrites `Host` with the name it accepted. The app compares that host to `institute_domains` again.

Automated redirects between platform subdomain and customer domain are out of scope and default off.

---

## 23. SSL provisioning and renewal

Logical `domain_ssl_certificates`: domain id, issuer, serial or fingerprint, not-before, not-after, status, last error class, renewal timestamps. No private key and no account key in Postgres. Keys stay on the edge or in the secrets manager the ACME client already uses for the apex.

Adapter interface (later code): start, status, renew. The domain service calls the adapter. Providers can change without rewriting state rules.

Status becomes `active` only when the adapter reports a certificate that chains and matches the hostname. `provisioning` is not active. Renewal moves to `renewal_pending` and back to `active` on success. Failure leaves the previous certificate in place until expiry, sets `failed` or stays `active` with an error if the current cert is still valid, and notifies operators. Expired certificates clear serving (`is_active` false) so the name fails closed rather than serving HTTP.

Production HTTP for tenant hosts redirects to HTTPS only after a certificate exists. The platform apex already redirects HTTP to HTTPS. That rule is not copied onto unverified customer names; unverified names are not on the serving vhost.

Dev: `ssl_status = not_required` is stored only when the environment flag allows it, and production boot checks refuse to serve those rows.

### Provider-independent DNS and certificate adapters

No DNS vendor and no ACME client is selected. The repo’s apex uses certbot and nginx for `applyxai.com` only. New names go through adapters. Vendor choice is an operations step behind those interfaces, not an architecture fork.

**DNS adapter**

- Publish and remove the ownership TXT at `_applyxai-verification.{hostname}`.
- Publish the platform wildcard record (`*.applyxai.com`) to the edge.
- Idempotent upsert. Credentials live in the secrets store, not in Postgres and not in `institutes.settings`.
- Ownership proof is a **read** through the configured recursive resolver, not the vendor’s “record saved” response and not a CNAME check.
- Failures return an error class. They do not set `verified` or `is_active`.

**Certificate adapter**

- Wildcard lifecycle for `applyxai.com` and `*.applyxai.com`: DNS-01, store metadata only (issuer, fingerprint, not-before, not-after, status). Private keys stay on the edge or in the existing certificate store.
- Custom names: HTTP-01 after the name is on the **edge** allowlist and DNS points at the edge. TXT ownership is a separate earlier step.
- `active` is set only after the adapter reports a chain that matches that hostname.
- A daily check reads `not_after`. Inside 14 days the status moves to `renewal_pending` and operators are notified. Renewal uses the same adapter.
- If renewal fails and the current certificate is still valid, keep serving and record the error. If the certificate is expired or missing, set `is_active` false so the name fails closed.
- Recovery is retry through the adapter, or a fresh TXT if ownership was revoked. There is no manual SQL update that marks SSL active.

**Two allowlists**

| List | Holds | Does not do |
|---|---|---|
| Application registry | Normalized hostnames and their verification, routing, and SSL state | Terminate TLS |
| Edge proxy allowlist | Names the proxy will accept for TLS and then forward with `Host $host` | Decide the tenant by itself |

A pending domain is in the application table and not on the edge. The edge list is generated from names that are allowed to attempt TLS (SSL provisioning or serving). Unknown names hit `default_server` and are not proxied. The app looks up the forwarded Host again and still fail-closes. Neither list is `X-Forwarded-Host` from the browser.

This phase does not change DNS, certificates, or nginx.

---

## 24. PostgreSQL isolation and RLS strategy

Four options:

| Option | Fit |
|---|---|
| Application filters only | What the code does now. Necessary on SQLite tests. Insufficient as the only production barrier once more writers exist. |
| RLS | Right later step for tables that have `institute_id`. Ineffective if the pool leaks `SET app.institute_id` across requests or if the app role owns the tables and bypasses RLS. |
| Composite foreign keys `(institute_id, id)` | Useful for new child rows that must not point at another tenant’s parent. Expensive to retrofit onto `users` and resumes, which are not institute-owned. |
| Database per institute | Breaks one `users` email, admin analytics, partner commissions, and a single `DATABASE_URL`. Not this program. |

**Phased recommendation:**

1. **Now (first implementation after acceptance):** application-level checks on every institute query, plus unique and check constraints on the new domain tables. Tests cover cross-tenant IDs. This is the gate for feature work.
2. **Next Postgres-only hardening:** RLS on **new** domain tables and on existing institute-scoped tables (`institute_members`, `institute_seats`, `institute_assignments`, `institute_invites`). Policy: app role may access rows where `institute_id` equals `current_setting('app.institute_id', true)::uuid`, or the session is marked platform-admin for audited admin paths. Use `set_config('app.institute_id', ..., true)` so it is transaction-local. On connection checkout, reset the setting. Migrations and superuser connections are separate roles that are not the request pool. Prove with a test that connection A’s tenant cannot be seen on connection B after return to the pool. Until that test passes, do not describe RLS as enabled.
3. **Do not** force `institute_id` onto `resumes`, `applications`, or `automation_jobs`. Isolation there is `user_id` plus the assignment existence check. A security-barrier view can be considered later; it is not required to start domain serving.
4. **Separate databases** remain a contractual option for a future enterprise tenant, with an explicit exit plan. They are not the default architecture.

SQLite CI will not exercise RLS. A Postgres job is required before anyone marks phase 2 of this strategy done.

---

## 25. Database entity relationship design

Logical only. Alembic revision must follow `0041`. No migration in this phase.

```mermaid
erDiagram
  institutes ||--o{ institute_members : has
  institutes ||--o{ institute_seats : has
  institutes ||--o{ institute_assignments : has
  institutes ||--o{ institute_domains : has
  institutes ||--o| institute_branding : has
  users ||--o{ institute_members : joins
  users ||--o{ institute_assignments : student
  institute_domains ||--o{ domain_verification_challenges : has
  domain_verification_challenges ||--o{ domain_verification_attempts : logs
  institute_domains ||--o{ domain_ssl_certificates : has
  institute_domains ||--o{ domain_history : records
  users ||--o{ resumes : owns
  users ||--o{ automation_jobs : owns
  institutes ||--o{ admin_actions : "nullable institute_id"
```

New tables:

| Table | Purpose | Delete |
|---|---|---|
| `institute_domains` | Registry | Soft-remove via `removed_at`. FK to institute **RESTRICT**. Deleting a domain does not delete users |
| `domain_verification_challenges` | Hashed token, expiry, consumed/revoked | Cascade only if the domain row is hard-deleted by an operator script; normal removal keeps history |
| `domain_verification_attempts` | Outcomes, no token | Same |
| `domain_ssl_certificates` | Metadata, no private keys | Same |
| `domain_history` | Append-only actor, action, old/new state, request id, reason | No secrets |
| `institute_branding` | One row per institute | Delete with branding only, not candidates |

`institutes` gains `slug` (unique, not null for new rows; backfill for existing rows in the migration phase). It does not gain hostname columns.

`admin_actions` stays the append-only super-admin log (`AdminAction` today: `admin_id`, `admin_email`, `action`, `target_user_id`, `target`, `details`; rows are only added). The next migration after `0041` adds nullable `institute_id` FK to `institutes.id` **ON DELETE SET NULL**, indexed. Institute and domain events set it. Platform events (SMTP, plans, a user who is not acting inside an institute) leave it null. Domain history remains the domain trail. Neither store stores TXT tokens, passwords, or cookie values.

Attribution for every new privileged write: actor user id, actor email snapshot, action, target label, nullable `institute_id`, previous and new state in `details` or `domain_history`, timestamp, request id, and a reason when the action is a waiver, rejection, or removal.

Retention: no purge job. Rows stay for the life of the database, same as today’s audit table. A future purge, if ever added, must keep rows at least two years and must not run as part of the first domain release. Backups follow the existing Postgres backup. Domain removal does not delete audit rows.

`institutes.settings` is unchanged in role.

---

## 26. API architecture

Not implemented. Prefixes match the app: `/api/admin` already requires `require_admin`. `/api/institute` uses institute membership.

Extend existing admin institute routes. Do not add a second institute collection.

| Method | Path | Who |
|---|---|---|
| GET | `/api/admin/institutes/{id}/domains` | Super admin, platform host |
| POST | `/api/admin/institutes/{id}/domains` | Super admin. Validates and reserves hostname |
| GET | `/api/admin/institutes/{id}/domains/{domain_id}` | Super admin |
| POST | `.../approve` and `.../reject` | Super admin. Custom requests only |
| POST | `.../verify` | Issues a challenge. Response may include the token once |
| POST | `.../verify/check` | Runs DNS check. Rate-limited |
| POST | `.../primary` | Transactional primary switch. No redirect |
| POST | `.../suspend` and `.../reactivate` | Super admin |
| DELETE | `.../domains/{domain_id}` | Soft-remove. Institute and users remain |
| GET | `.../history` and `.../status` | Super admin. Status includes verification, routing, SSL expiry. Tokens omitted |

Campus `POST /api/institute/domain-requests` is **not** in the first release. Only super admins register, verify, activate, suspend, or remove domains, and each of those writes is audited. A campus request API can be added in a later phase and still must not approve, verify, activate, or attach a name to another institute.

Resolver-backed public:

| Method | Path | Who |
|---|---|---|
| GET | `/api/site/tenant` | Anonymous. Serving host returns public branding and institute display name. Platform host returns platform CMS. Unknown host 404 |

Existing routes that must **grow a resolver check** in a later phase, not a new resource:

- `/api/institute/*` — membership must match resolved institute (§8).
- Student invite and student read paths — assignment must match resolved institute.
- `/api/admin/*` — platform host only.
- Login, refresh, password reset — §9.

No route trusts a body `institute_id` as the tenant.

---

## 27. Existing frontend extension strategy

One module: `frontend/src/pages/admin/Orgs.tsx`.

- `AdminInstitutesPage` stays the list and create flow. Create still calls `POST /api/admin/institutes`. After the backend generates a slug and platform domain, the list may show the hostname returned by the existing institute payload once that field exists.
- `AdminInstitutePage` stays `/admin/institutes/:id`. Add a **Domains** region on that page: table of hostnames, type, primary, verification, routing, SSL, expiry, and actions (add, DNS instructions, check, primary, suspend, reactivate, remove, history). Reuse `Card`, `Table`, `Badge`, `Button`, and the existing confirm dialog pattern in that file.
- Do not add `pages/admin/Institutes.tsx` or a second nav item.
- Client functions go next to the current `admin.institute*` methods in `frontend/src/services/endpoints.ts`, with types in `frontend/src/types.ts`.
- The UI shows SSL and verification only from API fields. It does not invent “active”.
- Campus portal branding, when implemented, reads `GET /api/site/tenant` (or the institute profile) for the current host. Login screens on a campus host use that payload. The apex marketing site keeps platform CMS.

`/institute/*` remains the campus workspace. It is not a second registry.

---

## 28. Security threat model

| Threat | Prevention | Detection | Test |
|---|---|---|---|
| Host header injection | Edge `server_name` allowlist; app uses proxy Host; ignore client `X-Forwarded-Host`; exact registry match | Log unknown host and forwarded-host mismatch | Request with foreign Host and with spoofed `X-Forwarded-Host` does not change tenant |
| Domain takeover | TXT before serving; partial unique hostname; no auto-transfer; removed names are not serving | History row on every claim attempt; alert on unique violation | Second institute cannot insert the same hostname |
| DNS challenge replay | Hash at rest, expiry, `consumed_at`, new token per attempt | Attempt log without token | Old token and expired challenge fail |
| Token exposure | Token only in the one create response; absent from logs, history, and status | Log review / test spy on audit payload | Audit JSON has no token string |
| Cross-tenant IDOR | Resolver institute id, not body id; membership and assignment checked to that id | 403/404 metrics | Institute A token cannot read institute B domain or student |
| Cross-tenant candidate data | Assignment edge required; email match is not access | Same | User assigned only to B is invisible on A’s host |
| Cookie leakage | No `Domain` attribute; no parent cookie; CSRF per host | Cookie attribute assertions | Cookie set on host A is not stored for host B |
| Login-as escalation | One-time code bound to admin, user, institute, host; admin session not overwritten on the campus host | `admin_actions` issue/redeem | Replayed code fails; campus response does not set the admin’s platform cookie |
| Cache contamination | Keys include hostname or institute id; invalidate on domain write | Canary: two hosts, two payloads | Suspended domain is not served from cache |
| Background-job confusion | Institute id argument reloaded in the task; no worker-global tenant | Task logs include institute id | Job for A cannot update B’s domain row |
| File authorization | User path plus assignment check; branding prefix is institute id | Denied download log | Member of A cannot GET B’s logo key or an unassigned resume |
| AI memory leakage | Load context only for the assigned `user_id` | Trace ids | Prompt assembly test with two users |
| Agent privilege escalation | Staff routes platform-only; `assert_candidate_assignment` unchanged; agents are not members | 403 on staff route via campus host | Agent without assignment gets 403; agent is absent from `institute_members` |
| SSL failure | Serving bit stays off until `active`; expiry clears serving | Renewal failure alert | Mock provider failure does not set `ssl_status=active` |
| Domain reassignment | No update of `institute_id` on a live row; new owner creates a new row only after `removed_at` | History `reassignment_attempt` | PATCH institute id on a domain is rejected |
| Unverified activation | Check constraint and service gate | Audit of rejected transition | `is_active` update while verification is `pending` fails |
| Redirect confusion | No redirect between aliases and primary | Response has no 301 for those hosts | Alias GET returns 200 for the same tenant, not a redirect |

Secrets (passwords, ACME account keys, raw TXT tokens) are out of ordinary logs.

---

## 29. Monitoring and audit architecture

Write `domain_history` and `admin_actions` for: institute created (existing), platform subdomain reserved, custom domain requested, approved, rejected, challenge created (no token), check attempted, verified, routing changed, SSL active, SSL failed, renewal failed, primary changed, suspended, reactivated, removed, reassignment rejected, unknown-host spike, cross-tenant 403.

Each history row: actor id, institute id, domain id, action, previous state, new state, time, request id, reason, safe metadata.

Operational signals (later): DNS check failure rate, certificate expiry inside 14 days, renewal errors, invalid host rate, cross-tenant denials, time from verify to SSL active, Celery task failures for domain jobs.

Unknown-host responses are generic. They do not echo the caller’s desired institute.

---

## 30. Backup and disaster recovery implications

Domain rows and branding metadata are in the same Postgres backup as `institutes`. Restore brings back hostnames and status flags. It does not restore edge allowlists or live certificates. After a database restore, an operator must reconcile nginx maps and on-disk certs before serving bits are trusted. A restored `is_active` flag is not evidence that the certificate file survived.

Private keys are outside the database backup. Document their backup with the existing Let’s Encrypt `/etc/letsencrypt` practice used by `scripts/nginx/applyxai.conf`. Losing the ACME account key means re-issue, not restore-from-SQL.

Verification token hashes in a backup must not be reversible. Clear tokens are not stored.

Deleting a domain row in a restore drill must not be scripted as a delete of `institutes` or `users`.

Candidate files under `STORAGE_DIR` stay in the file backup. Branding keys are a new prefix in that same backup. RLS policies, once added, must be in migrations so a restore-plus-migrate path recreates them. Application filters still work if RLS were absent after a partial restore.

---

## 31. Migration and rollout strategy

Depends on explicit acceptance of this document. Not started.

| Stage | Work | Needs |
|---|---|---|
| 0 | This architecture | Done when accepted |
| 1 | Specification pack listed in the master prompt (API, threat model, DNS guide) if still required before code | Docs only |
| 2 | Alembic after `0041`: `slug`, domain tables, branding table, constraints. Backfill slugs. No serving | Database |
| 3 | Domain service and admin APIs, audit, tests with a fake DNS and fake ACME adapter | Backend |
| 4 | Domains region on `AdminInstitutePage` | Frontend |
| 5 | Resolver in **log-only** mode: compute tenant, do not enforce, compare with membership | Backend |
| 6 | Wildcard DNS and wildcard certificate. Then allow platform subdomains to become serving | DNS provider, certificate provider, nginx |
| 7 | Enforce resolver on `/api/institute` and login | Backend |
| 8 | Customer TXT check against a real resolver in staging | DNS |
| 9 | Customer HTTP-01 and edge allowlist | Certificate provider, nginx, production deploy |
| 10 | Login-as one-time code | Backend, frontend |
| 11 | Postgres RLS on institute-scoped tables, pool-reset test | Database, backend |
| 12 | Production GO/NO-GO separate from unit tests | Operations |

Existing institutes keep working on the platform host through stage 5. Stage 7 must not ship before stage 6, or HSTS will break new subdomains.

Rollback of enforcement is a flag that returns institute APIs to membership checks without hostname. Rollback of a migration drops only the new tables and `slug`. It must not drop `institutes` or user tables. Domain `ON DELETE RESTRICT` prevents a domain cleanup from cascading into candidates.

---

## 32. Testing strategy

Use the existing pytest stack and Vitest. Mock DNS and ACME in CI. Label those tests as mocks.

Backend: slug uniqueness, reserved names, malformed hosts, duplicate hostname, TXT match, bad token, expired challenge, replay, activation while unverified, suspend, reactivate, remove domain while institute and user rows remain, primary switch leaves aliases active, two institutes with three names each resolve only to themselves, spoofed forwarded host, membership on the wrong host, two memberships do not select the newest row, agent without assignment, agent not a member, cookie flags have no `Domain`, login-as code replay.

Database: unique indexes, one primary, FK restrict, concurrent primary updates, migration upgrade and downgrade on a copy.

Frontend: `Admin.test.tsx` extends the existing institute page with a domains region and mocked statuses, including a pending SSL state that must not render as active.

Postgres: one job for RLS and pool reset when that stage starts. SQLite tests do not count as RLS evidence.

A test that uses a fake resolver does not count as production DNS or production SSL.

---

## 33. Production readiness criteria

All of the following are required before a custom domain is called production-ready. Unit tests alone are not enough.

- Wildcard DNS and wildcard certificate installed; a real `{slug}.applyxai.com` completes TLS.
- Apex HSTS `includeSubDomains` understood; no HTTP-only subdomain.
- Customer name: TXT verified via the configured resolver, edge allowlist contains the name, certificate status `active` from the real ACME adapter, HTTP redirects to HTTPS, both the platform subdomain and the customer name return the same institute without a redirect.
- Unknown name hits the default server and the app fail-closed path.
- Suspended domain and suspended institute do not serve.
- Login cookies are host-only; login-as uses the one-time code.
- Admin domain actions write history without tokens.
- Backups include the new tables; certificate files have an operator backup path.
- Rollback flag for enforcement is documented.

GO/NO-GO is a later phase. This architecture does not issue a GO.

---

## 34. Risks, trade-offs, and decision register

### Trade-offs accepted here

- One database and application filters first, RLS second. Faster to fit the current SQLAlchemy sessions; weaker until phase 11 tests pass.
- Candidates stay global users. Simpler than cloning accounts; requires discipline on every new student endpoint.
- No cross-domain SSO. Stronger cookie isolation; users with two campuses sign in twice.
- Platform subdomain skips TXT. Safe only while the DNS zone is ours and reserved labels are blocked.
- Primary domain does not redirect. Operators must not expect a canonical 301.

### Risks

- Enabling institute subdomains before the wildcard certificate breaks them under existing HSTS.
- Forgetting to reset `app.institute_id` would make RLS look enabled while leaking rows. That is why RLS is gated on a pool test.
- `login-as` left on the old cookie replacement would put a campus session on the admin host or the reverse.
- A hostname can be registered again only after the 30-day `reuse_after` instant, or after an audited cooldown waiver. Serving still requires a new ownership check for custom names and a certificate check. The edge map must drop the old name before the waiver.
- `membership_for()` left in place beside the new resolver would reintroduce newest-row selection. The later implementation should replace it, not wrap it silently.

### Decision register

Selected in Phase 1.1. Status is **selected, not accepted**, until the user accepts this architecture. No code has been written for them.

| ID | Topic | Selected decision | Reason | Security impact | Implementation phase | Status |
|---|---|---|---|---|---|---|
| D3 | Custom domain administration | Only super admins register, verify, activate, suspend, or remove domains. Campus domain requests wait. Every privileged call writes `admin_actions` and `domain_history` without tokens | Matches `require_admin` on `/api/admin` and avoids a second approval path before the registry exists | Campus admins cannot attach a hostname | Stage 3 APIs. Request API is a later phase | Selected |
| D4 | Candidate file visibility | Institute access is the roster and counts in §13. No file bytes, resume documents, application answers, or portal credentials. Define no further document API until that table is enforced | `student_detail` already calls `_candidate` (resume names, recent applications, interviews). New work must not widen that | Stops one campus from reading another campus’s or the candidate’s global files | Permission is binding now. Narrowing the existing payload is a later change, before any document route | Selected |
| D5 | Domain reuse | 30-day cooldown after removal. Hostname cannot be claimed by any institute during the cooldown. Fresh TXT before a custom name serves again. Waiver is super-admin, reasoned, audited, and does not activate or skip verification | Stops a quick reassignment from looking like an automatic transfer | Blocks takeover during the window; waiver cannot skip TXT or SSL | Stage 2 column `reuse_after`. Stage 3 enforcement | Selected |
| D6 | Admin audit records | Nullable `institute_id` on `admin_actions`, ON DELETE SET NULL. Null for platform-wide events. Append-only, no purge in the first release, minimum two years if a purge is ever added | Fits the current append-only `admin_actions` shape without a second audit product | Institute events can be queried without putting tokens in `details` | Stage 2 migration | Selected |
| D7 | Multiple memberships | More than one active membership requires an explicit `selected_institute_id`. Never the newest row. On a campus host the id must equal the resolved institute and a live membership | Replaces `membership_for()` order-by `created_at` | Wrong campus cannot be chosen by insert order or a client id | Stage 7, with resolver enforcement | Selected |
| D8 | Local development hostnames | `{slug}.localhost` when a dev flag is on. HTTP and `ssl not_required` stay in development only. Production ignores `.localhost` | Loopback names need no public DNS and keep host-only cookies | Dev names cannot satisfy production trust | Stage 5 tests. No nginx change in this phase | Selected |
| D1 | DNS provider | Adapter only. Proof of ownership is the trusted resolver’s TXT answer | The repo does not name a DNS vendor | Vendor API success is not verification | Stage 6 operations, behind the adapter | Selected |
| D2 | ACME provider | Adapter only. Wildcard DNS-01 for `*.applyxai.com`. HTTP-01 per custom name. Expiry watch at 14 days. Failure and recovery in §23 | Apex certbot stays the current edge tool and is not assumed for every new name | App cannot mark SSL active | Stage 6 and 9 | Selected |

### Deferred operational selections

These are not open architecture decisions. They are names an operator picks when implementing the adapters:

- Which DNS vendor account publishes the wildcard.
- Which ACME client binary issues new certificates.

### Decisions that remain unresolved

None for this architecture. Vendor product names are deferred above on purpose. Phase 2 still waits for explicit acceptance.

### Explicit non-goals

- A second institute admin app.
- A parallel `tenants` table.
- Automatic redirects between aliases and the primary.
- Storing hostnames or TXT tokens in `institutes.settings`.
- Making internal agents institute members.
- Database-per-tenant as the default.
- Claiming production DNS or SSL from this document.

---

## 35. Security scenarios

Expected behaviour once the later implementation exists. None of these controls run today.

| Scenario | Expected behaviour |
|---|---|
| Two institutes assign the same candidate | Two `institute_assignments` rows, one `users` row. Host A authorizes assignment A only. Host B does not see A’s seat, notes, or counts. Email equality grants nothing. |
| One user, multiple institute memberships | No newest-row choice. Platform host waits for `selected_institute_id` that matches an active membership. Campus host allows the request only when that membership is for the resolved institute. |
| One institute, several verified domains | Each serving name resolves to the same `institutes.id`, branding, and membership rules. No redirect between them. |
| Primary domain changes | The chosen serving name becomes the only `is_primary`. Other serving rows stay `is_active`. Links may prefer the new primary. Browsers on an alias stay on that alias. |
| Domain removed, later requested by another institute | `reuse_after` is 30 days. Both institutes are refused until then. After that, a new row and a new TXT are required. The old verification does not transfer. A waiver is audited and still does not serve. |
| Suspended institute, domain row still marked active | Resolver fail-closes. Institute status is checked, not only `is_active` on the domain. |
| Login-as code redeemed on the wrong hostname | Reject. Code is bound to one hostname and one institute. No session cookie is set. Attempt is audited without the raw code. |
| Expired or reused login-as code | Reject. Single use and a short TTL. A second redeem fails. |
| Untrusted `X-Forwarded-Host` | Ignored unless the immediate peer is the trusted proxy and the value equals the Host that proxy already accepted. Tenant does not change. |
| Pooled database connection after a tenant transaction | `app.institute_id` is transaction-local and cleared on checkout. The next request must not see the previous tenant. Until the pool test passes, RLS is not described as on. Application filters still apply. |
| Candidate requests another institute’s documents | Deny. Own files only on an allowed host. The other institute’s branding objects and any student documents are not readable. Assignment to institute A does not authorize institute B’s files. |

---

## Diagram appendix

### Hostname to tenant

```mermaid
flowchart TD
  Req["Incoming request"] --> Host["Take Host from trusted proxy"]
  Host --> Norm["Normalize to A-label"]
  Norm --> Bad{"Valid hostname?"}
  Bad -->|no| Fail["Fail closed"]
  Bad -->|yes| Plat{"Platform host?"}
  Plat -->|yes| Pctx["Context platform"]
  Plat -->|no| Look["Exact lookup serving domain"]
  Look --> Hit{"Row and institute active?"}
  Hit -->|no| Fail
  Hit -->|yes| Tctx["Context institute_id and domain_id"]
  Pctx --> Sess["Authenticate cookie or public route"]
  Tctx --> Sess
  Sess --> Mem{"Member or assignment or staff rule for this context?"}
  Mem -->|no| Deny["403 or 404"]
  Mem -->|yes| Handler["Existing service layer"]
```

### Authentication and membership

```mermaid
flowchart TD
  Login["Login on a host"] --> Res["Resolve context"]
  Res --> Kind{"Context"}
  Kind -->|platform several memberships| Pick["Explicit selected_institute_id"]
  Kind -->|platform one membership| Roles["Store that membership and recheck"]
  Kind -->|institute| Gate{"Membership or assignment for this hostname's institute?"}
  Pick --> Roles
  Gate -->|no| Deny["Generic denial"]
  Gate -->|yes| Cookie["Set host-only session cookies"]
  Roles --> Cookie
  Cookie --> Next["Later request"]
  Next --> Recheck["Resolve host again and reload membership or assignment"]
  Recheck --> Ok["Allow route"]
```

### Candidate and institute data

```mermaid
flowchart LR
  User["users global identity"]
  InstA["institutes A"]
  InstB["institutes B"]
  AsgA["assignment A"]
  AsgB["assignment B"]
  Files["resumes applications automation files by user_id"]
  User --> AsgA
  User --> AsgB
  InstA --> AsgA
  InstB --> AsgB
  User --> Files
  AsgA -.->|"roster and counts for campus A only"| Files
  AsgB -.->|"roster and counts for campus B only"| Files
```

### Internal agent access

```mermaid
flowchart TD
  Agent["staff_members on platform host"] --> Perm["staff permission"]
  Perm --> Map{"staff_candidate_assignments for this user?"}
  Map -->|no| Deny["403"]
  Map -->|yes| Read["Read that candidate"]
  Campus["institute host"] --> Block["Staff and admin routers not served"]
  Agent -.->|"not inserted"| Members["institute_members"]
```

### DNS and SSL

```mermaid
flowchart LR
  Add["Domain row in the app registry"] --> Txt["TXT via DNS adapter"]
  Txt --> Own["Trusted resolver exact match"]
  Own --> Edge["Edge allowlist then HTTP-01"]
  WildCert["Wildcard DNS-01 for *.applyxai.com"] --> PlatReady["Platform subdomain may serve"]
  Edge --> Active["ssl_status active only after validation"]
  Active --> Serve["is_active"]
  PlatReady --> Serve
  AppList["App allowlist"] --> Serve
  EdgeList["Edge allowlist"] --> Serve
```

### Production deployment topology

```mermaid
flowchart TB
  Browser["Browser"] --> DNS["DNS"]
  DNS --> Edge["Reverse proxy"]
  Edge --> Def["default_server static error"]
  Edge --> ApexV["vhost applyxai.com"]
  Edge --> WildV["vhost *.applyxai.com"]
  Edge --> CustV["vhost per customer name after allowlist"]
  ApexV --> API["FastAPI"]
  WildV --> API
  CustV --> API
  API --> PG["Postgres"]
  API --> Redis["Redis"]
  API --> Files["STORAGE_DIR"]
  Worker["Celery worker"] --> PG
  Worker --> Redis
  ACME["ACME client"] --> Edge
```

---

## Acceptance check for this phase

| Criterion | Result |
|---|---|
| Existing system represented from the Phase 0 audit | Yes |
| Generated subdomain, custom apex, many custom subdomains, simultaneous access, one primary, no automatic redirect | Yes |
| No second institute registry | Yes |
| Candidate ownership and multi-institute access decided | Yes, §11 |
| Internal agents remain staff with assignment checks | Yes, §12 |
| Host-only cookies and login-as redesign | Yes, §9–§10 |
| DNS and SSL dependencies separated from app code | Yes, §21–§23 |
| RLS justified and not claimed as already effective | Yes, §24 |
| Diagrams present | Yes, §3 and appendix |
| Threats have prevention, detection, and tests | Yes, §28 |
| Implementation dependencies explicit | Yes, §31 |
| Decision register and remaining gaps | Yes, §34. No architecture decision left open. Vendor names are operational |
| Security scenarios | Yes, §35 |

**Phase 1 status:** READY FOR ARCHITECTURE ACCEPTANCE. Not accepted.

No application code, schema, migration, nginx config, or authentication behaviour was changed to produce this document. Phase 2 waits for explicit acceptance.
