# Phase 15 — HTTPS, Nginx, and the deployment edge

**Live validation: BLOCKED.** This phase did not change DNS, did not install certificates, and did not edit a running Nginx process.

Prepared files already in the repository:

- `scripts/nginx/applyxai.conf` — port 80 redirects to `https://applyxai.com`, TLS certificate paths under `/etc/letsencrypt/live/applyxai.com/`, `www` redirects to the apex host, and `/api/` proxies to `127.0.0.1:8000` with `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto`.
- `scripts/nginx/applyxai-security-headers.conf` — HSTS with `includeSubDomains`, `nosniff`, referrer policy, `SAMEORIGIN`, permissions policy, and a content security policy.
- `scripts/nginx/applyxai-edge.prepared.conf` — additional prepared edge configuration. It was not applied.

## Operator rules

Apply the prepared site only when the certificate for the apex and every hostname that would be covered by `includeSubDomains` is valid. Do not remove HSTS to work around a missing certificate. Restrict `TRUSTED_PROXY_IPS` to the reverse proxy addresses. The application rejects a wildcard proxy list in production.

Session cookies are host-only, `HttpOnly` for access and refresh, and `SameSite=lax`. `COOKIE_SECURE` cannot be false when `APP_ENV=production`. The CSRF cookie remains readable by the SPA, and state-changing requests with an auth cookie must send `X-CSRF-Token`.

Unknown hosts are not given a tenant by a client-supplied identifier. Custom-domain behavior stays behind the existing domain registry and `TENANT_ENFORCEMENT=false`.

Certificate expiry monitoring, live TLS handshake checks, and renewal were not executed. Treat them as open production blockers until an operator with deployment authorization records the handshake and the renewal timer.
