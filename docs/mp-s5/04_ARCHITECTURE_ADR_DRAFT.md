# MP-S5 ADR draft — Hybrid eleven-worker workforce

**Status:** **ACCEPTED** (owner D1–D5 recorded 2026-12-08; D6 deferred).  
**Date:** 2026-12-08  
**Freeze parent:** `df855b2db4f288c1e7dc0bdbb07db499ec87b785` · Branch: `feature/mp-s5-workforce-1.3.0`  
**Still deferred:** push, deploy, live portal/signup/submit/email, paid provider activation.  
**Dual-system addendum:** see `10_DUAL_SYSTEM_ADR.md` (STANDARD / HYBRID / WORKFORCE coexistence; Alembic `0077`).

## Context

ApplyX AI 1.2.27 already contains discovery, matching, profile/resume AI, portal/signup automation, application prep/execution, and mail-apply — behind fail-closed live gates. Marketing correctly states the multi-agent workforce is not implemented. MP-S5 proposes release **1.3.0** as a hybrid workforce: eleven logical workers with typed contracts that **reuse** those engines, plus a new **Candidate Account Creation Agent** after matching and eligibility QC.

## Decision (proposed)

1. **Hybrid, not eleven LLMs.** One registry + Career Manager task graph; specialists are adapters over existing services; LLMs used for conversation, planning ambiguity, drafting, and semantic QC only.
2. **PostgreSQL authoritative; Redis/Celery for coordination.** No new microservices unless later justified. Add durable `ai_*` workflow/task tables; transactional outbox is **missing today** — prefer introduce outbox or equivalent reliable enqueue in phases 07–10.
3. **Account Creation is a first-class worker (06)** with states from the MP-S5 spec; wraps `portal_*` + `job_signup_*`; guest and existing-account routes take precedence; mock readiness never equals live READY.
4. **Workforce feature flag default OFF.** Preserve `ALLOW_LIVE_EXTERNAL_ACTIONS`, `JOB_SIGNUP_AUTOMATION_ENABLED`, destination/Playwright flags. Payment flags never unlock signup/submit.
5. **Interview coaching stays outside the registry.**
6. **Initial release scope:** internal preparation, mock registration, mock applications only. Live signup is a separate portal-by-portal opt-in after owner approval.

## Consequences

- Faster delivery via reuse; risk of over-coupling to staff/HITL APIs — mitigate with typed adapter boundaries.
- Schema growth (`ai_workers`, workflows, tasks, approvals, portal registration attempts) — migrate from filesystem head `0074` on disposable PG; current `applyxainew_dev` volume lacks `alembic_version` and must be migrated before cert.
- Product honesty: no public eleven-worker claims until Definition of Done in MP-S5 §11.

## Alternatives considered

| Alternative | Why rejected (proposed) |
| --- | --- |
| Eleven independent agent products | Duplicates engines; weak audit; cost explosion |
| Rename Internal Agent to Career Manager | Conflates human staff with AI worker; breaks RBAC semantics |
| Live signup in first 1.3.0 cut | Violates release boundaries and containment |

## Open questions for owner

- Initial mock portal identity and first pilot connector (D4).
- Whether outbox is mandatory in first schema wave or Celery-direct with idempotency keys is acceptable interim.
- Branch name / VERSION bump policy for 1.3.0 vs keeping `1.2.27` until freeze commits land.
