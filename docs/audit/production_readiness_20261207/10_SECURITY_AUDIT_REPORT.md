# Security audit report — PR-20261207

**Scope:** Authorized local review + automated isolation/auth tests. No destructive external scanning. No production host penetration in this session.

## Findings

| ID | Sev | Finding | Evidence | Remediation |
|----|-----|---------|----------|-------------|
| SEC-PR-001 | **P0** | Live apply/discovery flags default **ON** in `config.py` | Settings snapshot; four-partials closure | Force `False` in production env; fail-closed startup check |
| SEC-PR-002 | **P0** | Candidate resume isolation test failing | `test_resumes_are_private` KeyError | Fix API/plan seeding; re-run isolation suite |
| SEC-PR-003 | **P1** | OpenAPI `/api/docs` exposed when `APP_ENV=development` on running server | Local GET 200 | Ensure production `APP_ENV=production` (disables docs) |
| SEC-PR-004 | **P1** | Dirty tree includes secrets-capable `.env` patterns; local secrets set | Settings lengths only | Keep secrets out of git; rotate if exposed |
| SEC-PR-005 | **P1** | Unattended LinkedIn/Facebook signup/apply enabled in product path | ASSISTED_ONLY emptied; BLOCKED_HOSTS empty | Legal review; captcha honesty insufficient for ToS |
| SEC-PR-006 | **P2** | Payment null provider + historic prod risk | `PAYMENT_PROVIDER=null` | Never enable paid plans without PSP + Form F |
| SEC-PR-007 | **P2** | ClamAV optional | Prior audits | Enable malware scan for resume uploads in prod |
| SEC-PR-008 | **P3** | AI prompt-injection suite | Not run as dedicated pack | Add adversarial tests for resume/JD AI |

## Tests

- Auth/isolation pytest: **FAIL** on resume privacy case.
- CSRF covered by existing auth tests (not re-listed individually).
- SSRF/robots: discovery hardening tests exist; full pack not isolated here.

## Classification

**Security: NO-GO contributors present (P0).** Do not ship with live-apply defaults and failing isolation.
