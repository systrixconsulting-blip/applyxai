# Security retest report — R2

**Status:** PASS WITH LIMITATIONS (focused certification pack; **66/66** in `r2_security_cert_junit.xml`)  
**Evidence:** `evidence/r2_security_cert.txt`, `evidence/r2_security_cert_junit.xml`

## Pack executed

```text
pytest backend/tests/test_security.py \
  backend/tests/test_isolation.py \
  backend/tests/test_external_actions_containment.py \
  backend/tests/test_resume_malware_scan.py \
  backend/tests/test_tenant_enforcement.py \
  backend/tests/test_auth_api.py
```

## Result

All tests in pack **passed** (exit 0). Coverage includes:

- Candidate isolation / IDOR-style ownership checks
- External action fail-closed containment
- CSRF / auth session behavior (auth API suite)
- Tenant enforcement
- Resume malware scan hooks (**ClamAV optional / typically mocked in CI** — not a live daemon certification)
- File upload security paths covered by resume malware + auth ownership tests
- Production startup validation covered indirectly via settings/containment defaults (full production boot drill remains ops)

## ClamAV distinction

| Mode | What was certified |
| --- | --- |
| Automated pack | Scan **hooks** and fail/allow behavior with test doubles / optional client |
| Live ClamAV daemon | **Not** certified in this pack |

**If ClamAV is optional in production:** retain upload size/type limits, ownership checks, storage isolation, and malware-scan hook wiring; accept residual risk of unscanned binaries until `CLAMAV_HOST` (or equivalent) is mandated and monitored. Document any waiver explicitly before production upload enablement.

## Production ops notes

| Control | State |
|---------|--------|
| OpenAPI /docs in production | Disabled when `APP_ENV=production` (`main.py`) |
| Live discovery / destinations / Playwright | Default **false**; break-glass requires `ALLOW_LIVE_EXTERNAL_ACTIONS` |
| ClamAV | Optional — configure `CLAMAV_HOST` in prod or document waiver |
| Checkout / PSP | Null provider; Form F still required before enablement |

Full OWASP penetration test outside this pack remains out of scope for automated cert.
