# MP-S5 — Owner decisions

**Date recorded:** 2026-12-08  
**Authority:** Owner authorization packet — ApplyX AI MP-S5 eleven-agent workforce implementation  
**Repository:** `D:\xampp\htdocs\applyxainew`  
**Baseline branch:** `socialapp` @ pre-freeze HEAD `0db18ad722ce5f3d5caa1d1aeab405b7f2294911`  
**VERSION:** `1.2.27` (no bump to 1.3.0 until separate authorization)

## Decision summary

| ID | Decision | Scope |
| --- | --- | --- |
| **D1** | **APPROVED** | Finalize and locally freeze the 1.2.27 safety-validation delta after successful certification |
| **D2** | **APPROVED** | Create `feature/mp-s5-workforce-1.3.0` only from the certified 1.2.27 release commit |
| **D3** | **APPROVED** | Hybrid eleven-worker workforce; reuse existing services; mock-first execution |
| **D4** | **APPROVED — MOCK DEVELOPMENT ONLY** | Portal/ATS capability assessment and mock adapters |
| **D5** | **CONDITIONALLY APPROVED** | Configurable AI budgets, task limits, retention policies, usage controls. **Do not** activate paid provider consumption or finalize production retention periods without separate approval |
| **D6** | **DEFERRED** | Remote push, hosted deployment, live portal account creation, live applications, outbound email, monetization |

## D1 — Freeze 1.2.27 safety baseline

| Field | Value |
| --- | --- |
| Decision | **APPROVED** |
| Constraint | Local commit only after successful certification |
| Push | Not authorized (see D6) |

## D2 — Feature branch

| Field | Value |
| --- | --- |
| Decision | **APPROVED** |
| Branch | `feature/mp-s5-workforce-1.3.0` |
| Parent | Successfully certified 1.2.27 release commit only |
| Constraint | Do not modify the frozen release branch after branch creation for workforce work |

## D3 — Hybrid architecture

| Field | Value |
| --- | --- |
| Decision | **APPROVED** |
| Architecture | Hybrid eleven logical workers over existing application services |
| Execution | Mock-first; not eleven independent LLM systems |

## D4 — Portal targets

| Field | Value |
| --- | --- |
| Decision | **APPROVED FOR MOCK DEVELOPMENT ONLY** |
| P0 | Internal mock career portal, mock ATS, existing mock destination |
| P1–P3 | Capability assessment only (Workday, SuccessFactors, Oracle, Taleo, Greenhouse, Lever, SmartRecruiters, LinkedIn, Naukri, Indeed, custom) |
| Live | Remains disabled |

## D5 — Budgets and retention

| Field | Value |
| --- | --- |
| Decision | **CONDITIONALLY APPROVED** |
| Allowed | Implement configurable budgets, task limits, retention policy knobs, usage controls |
| Not allowed without separate approval | Paid provider consumption activation; final production retention periods |

## D6 — Push / deploy / live (deferred)

| Action | Decision |
| --- | --- |
| Remote push | **DEFERRED** |
| Hosted deployment | **DEFERRED** |
| Live portal account creation | **DEFERRED** |
| Live applications | **DEFERRED** |
| Outbound email | **DEFERRED** |
| Monetization | **DEFERRED** |

## Standing restrictions

- No ApplyX AI Pro infrastructure use or modification  
- No destructive database operations without stop-and-report  
- No fabricated tests, signatures, or readiness claims  
- Payment / monetization flags never grant signup or submission permission  
- Workforce enablement must not implicitly enable external actions  

## Freeze commit / branch SHAs (fill after certification)

| Record | Value |
| --- | --- |
| 1.2.27 freeze commit | `df855b2db4f288c1e7dc0bdbb07db499ec87b785` |
| Feature branch tip at creation | `df855b2db4f288c1e7dc0bdbb07db499ec87b785` (branch created) |
