# MP-S5 — Portal capability matrix (draft)

**Status:** Proposed. Requires owner D4 (portal targets + methods).  
**Rule:** No claim of universal ATS support. Reviewed registry only.

## Capability classes

| Class | Meaning | Signup | Submit dependency |
| --- | --- | --- | --- |
| `guest` | Apply without account | NOT_REQUIRED | Documents + apply approval only |
| `existing_account` | Candidate already has login | Connect / verify only | Account READY |
| `new_account` | Registration supported via adapter | prepare → approve → execute | Account READY |
| `unsupported` | Known portal, no automation | MANUAL_REQUIRED | Manual handoff |
| `manual_only` | Explicit human path | MANUAL_REQUIRED | Manual handoff |

## Existing building blocks (inventory)

| Surface | Evidence | Live default |
| --- | --- | --- |
| Employer portals | `employer_portals.account_policy` ∈ required/optional/unknown | Human review (`permission_status`) |
| Portal account tasks | `portal_account_tasks` unique (candidate, portal) | Manual/`created_via` |
| Signup playbooks | `job_signup_playbooks.PLAYBOOKS` keys include naukri, indeed-india, foundit, shine, timesjobs, internshala, unstop, instahyre, cutshort, wellfound, linkedin, facebook-jobs, … | **Blocked** unless signup + live flags |
| Application mock destination | `mock.applyxai.test` (`MOCK_HOST`) | Mock-only executable |
| Seeded destinations | LinkedIn / Naukri / Facebook via Alembic `0074` | Live submit blocked |

Playbook presence ≠ reviewed portal capability for MP-S5. Each entry needs terms review, rate limits, redirect/domain validation, and explicit mock vs live certification.

## Proposed initial targets (owner must approve)

| Priority | Target | Proposed class | 1.3.0 mode | Notes |
| --- | --- | --- | --- | --- |
| P0 | `mock.applyxai.test` (or dedicated mock signup host) | `new_account` (synthetic) | **Mock only** | Required before any pilot |
| P1 | One owner-named pilot connector | TBD after review | Mock first; live deferred to D6 | Prefer official API if any; else permitted browser with challenges → human handoff |
| — | All other playbook sites | `unsupported` until reviewed | No traffic | Expand only after evidence |

## Mandatory controls (from MP-S5 §5)

Duplicate lock · scoped approval · allowlisted HTTPS · no secret-in-prompt · human OTP/MFA/CAPTCHA · no blind retry on UNKNOWN · mock mode makes **zero** external requests · payment flags never grant signup.

## Certification columns (to fill during phases 16–18 / rollout)

| Portal key | Capability class | Adapter | Terms version | Mock cert | Live cert | Kill switch |
| --- | --- | --- | --- | --- | --- | --- |
| mock.applyxai.test | new_account (synthetic) | mock | n/a | ☐ | n/a | global workforce flag |
| *(pilot TBD)* | ☐ | ☐ | ☐ | ☐ | ☐ | per-portal |
