# Release scope — ApplyX AI 1.2.27 (production candidate)

## In scope (shipped when CONDITIONAL GO is approved)

- Candidate registration, login, profile, preferences
- Resume upload/library (free plan: 1 library resume; paid packages per catalogue)
- Job discovery / marketplace browsing (read paths)
- Job matching / ranker (heuristic + learned blend when model present)
- Application preparation, tracking, mock destinations
- Mock interviews and included live-interview coaching tools
- Institute / partner / internal-agent surfaces already in tree
- Fail-closed live external apply, signup automation, and Playwright by default

## Explicitly OUT of scope for this release

| Capability | Control |
| --- | --- |
| 10-agent AI workforce (Career Manager + specialists) | Not implemented; removed from public marketing |
| Live monetization / checkout v2 | `ENABLE_MONETIZATION_CHECKOUT_V2=false` until **signed Form F** |
| Live board/ATS submit (LinkedIn, Naukri, Facebook, Greenhouse, …) | Flags off + `ALLOW_LIVE_EXTERNAL_ACTIONS=false` until governance |
| Job-site signup automation | `JOB_SIGNUP_AUTOMATION_ENABLED=false` |
| Production null payment provider | Rejected by production Settings validation |

## Acceptance for CONDITIONAL GO

1. Owner signs Forms A–E (engineering/process) and **Form F only if monetization will be enabled**.
2. If monetization stays off: Form F may be marked **DEFER**; checkout remains disabled.
3. Production env uses PostgreSQL + Redis + non-null PSP only when Form F / OD-01 authorize it.
4. No public copy claims a live multi-agent workforce.

## Full GO (later)

Requires Form F + PSP sandbox cert + AI workforce implementation (or permanent exclusion) + hosted load acceptance.
