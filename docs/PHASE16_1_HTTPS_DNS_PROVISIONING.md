# Phase 16.1 — HTTPS and DNS provisioning

No domain was chosen. No DNS record was created. Nginx was not installed on a public host.

When the owner has a hostname and DNS access:

1. Create an A or AAAA record for that hostname only. Do not change `applyxai.com` under this procedure.
2. Issue a certificate for that exact name. A wildcard needs DNS-01 and must not be mixed into the production apex file until every name under the wildcard serves HTTPS.
3. Keep HSTS `includeSubDomains` in `scripts/nginx/applyxai-security-headers.conf` for the production apex. Do not copy it onto `scripts/nginx/staging.prepared.conf`. That staging file is HTTP, loopback, and has no HSTS line.
4. After the staging names all serve HTTPS, add HSTS without `includeSubDomains` first. Add `includeSubDomains` only when each covered name has a certificate.
5. Set `TRUSTED_PROXY_IPS` to the proxy address, `CORS_ORIGINS` to `https://` origins, and leave cookies secure.
6. Renewal is the certificate client's timer. A failed renewal must not be fixed by deleting HSTS.

The loopback listener on `127.0.0.1:8088` is not a public deployment and is not evidence of TLS.
