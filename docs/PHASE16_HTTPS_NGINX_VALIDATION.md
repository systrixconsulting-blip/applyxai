# Phase 16 — HTTPS, DNS, and Nginx

**Status: BLOCKED.** Live DNS and live Nginx were not changed. No certificate was issued. No handshake was recorded.

Prepared files, still not installed:

- `scripts/nginx/applyxai.conf` listens on 443 for `applyxai.com` and `www.applyxai.com`, redirects port 80 to HTTPS, and proxies `/api/` to `127.0.0.1:8000`.
- `scripts/nginx/applyxai-security-headers.conf` sends HSTS with `includeSubDomains`, `nosniff`, a referrer policy, `SAMEORIGIN`, and a content security policy.
- `scripts/nginx/applyxai-edge.prepared.conf` rejects unknown hosts with `444` and `ssl_reject_handshake`. Its own comment says not to install it until a wildcard certificate for `*.applyxai.com` exists and renews. `update_server.sh` does not copy that file.

HSTS `includeSubDomains` was not removed and was not enabled on a new hostname. It stays in the prepared apex snippet until every name it would cover serves HTTPS.

Application controls that do not depend on a live proxy:

- Production rejects a trusted-proxy list of `*`, `0.0.0.0/0`, or `::/0`.
- Production requires explicit `https://` CORS origins and secure cookies.
- Unknown hosts are not turned into institutes while `TENANT_ENFORCEMENT` is false, and the enforced path uses the registered hostname rather than a client-supplied institute id.

Certificate renewal, apex, www, and an API hostname were not validated on a public resolver.
