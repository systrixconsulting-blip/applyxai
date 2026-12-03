# Phase 15.1 — Staging and HTTPS closure

**Hosted staging: BLOCKED.** **Live HTTPS: BLOCKED.** **Live Nginx: BLOCKED.**

No staging hostname, certificate, separate Redis, or separate object store was provided. DNS and the running Nginx configuration were not changed. Localhost tests are not a staging deployment.

Prepared files remain `scripts/nginx/applyxai.conf` and `scripts/nginx/applyxai-security-headers.conf`. HSTS with `includeSubDomains` stays in that file and was not weakened. Apply it only when every covered hostname serves HTTPS.

External prerequisites before this item can be retested:

- A hostname that is not the production apex.
- A certificate for that hostname.
- A PostgreSQL database, Redis database number or instance, file directory, and secrets that are not the development ones.
- Permission to install the prepared Nginx site on that host only.
