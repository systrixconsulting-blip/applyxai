# 11 — Security audit (OWASP-oriented, read-only)

**No destructive probing, no third-party attacks.**

---

## OWASP mapping (summary)

| Category | Control | Status | Evidence |
|----------|---------|--------|----------|
| A01 Broken access control | User isolation tests | **Strong** | `test_isolation.py` |
| A01 | Admin/staff deps | **Present** | `deps.py` |
| A02 Cryptographic failures | Argon2 + JWT | **Strong** | `test_security.py` |
| A03 Injection | SQLAlchemy ORM | **Typical** | No raw SQL in hot paths reviewed |
| A03 XSS | CSP on prod | **Partial** | CSP allows `'unsafe-inline'` styles |
| A04 Insecure design | Null payment on prod | **Fail** | AUDIT-DEEP-002 |
| A05 Misconfiguration | APP_ENV=development | **Fail** | AUDIT-DEEP-001, open API docs |
| A07 Identification failures | Rate limits | **Present** | Redis on prod; tests |
| A08 Software/data integrity | CSRF middleware | **Present** | `CSRFMiddleware` |
| A09 Logging | Admin audit log | **Partial** | Migration 0008 |
| A10 SSRF | AI httpx to configured base URL | **Risk** | Admin controls URL — review allowlist |

---

## CSRF

- Double-submit cookie pattern (`conftest.py` `csrf_headers`)
- Tests require CSRF on mutating routes (`test_resumes_api.py::test_upload_requires_csrf`)

---

## IDOR

- Cross-user access returns **404** for hidden resources (`test_isolation.py`) — intentional obscurity

---

## File uploads

- MIME/content validation (`test_resumes_api.py`)
- Size caps (`MAX_RESUME_BYTES`)
- ClamAV optional — **off on prod** (AUDIT-DEEP-007)

---

## Session security

- HttpOnly cookies (auth implementation — see `cookies.py`)
- `Secure` flag tied to production env — **broken while APP_ENV=development**

---

## Secrets

- `.env` on server not exfiltrated; grep limited to non-secret keys
- **Risk:** OpenAPI may document admin endpoints publicly (AUDIT-DEEP-003)

---

## Institute / candidate isolation

- Institute tests in `test_institute_partner.py` (bundle pass)
- Staff candidate assignment in `test_monetization_phase1.py`

---

## API rate limits

- Production Redis backend — **OK**
- Agent pair limits — `agent.py`

---

## Issues registry (security)

| ID | Severity | Title |
|----|----------|-------|
| AUDIT-DEEP-001 | CRITICAL | Production development mode |
| AUDIT-DEEP-002 | CRITICAL | Null payments |
| AUDIT-DEEP-003 | HIGH | Public OpenAPI |
| AUDIT-DEEP-007 | MEDIUM | No AV scan |
| AUDIT-DEEP-011 | HIGH | Cookie Secure coupling |

---

## Verdict

Application **security primitives are solid in code**, but **production deployment configuration fails enterprise bar**. **NO-GO** until AUDIT-DEEP-001–003 resolved and penetration test scheduled (master plan Stage 8).