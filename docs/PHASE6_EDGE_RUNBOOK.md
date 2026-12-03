# Phase 6 edge runbook

This runbook is the operator sequence for wildcard DNS, wildcard TLS, and custom-domain routing. The application does not publish DNS records or order certificates. `DNS_PROVIDER` and `ACME_PROVIDER` both default to `none`.

The live apex site is `scripts/nginx/applyxai.conf`. `scripts/update_server.sh` copies that file on deploy. Do not put a wildcard `server_name` in it until the wildcard certificate exists. The prepared proxy text is `scripts/nginx/applyxai-edge.prepared.conf`, and the installer refuses to treat it as ready.

## Current discovery (2 December 2026)

| Item | Observed value |
|---|---|
| Application origin | `http://127.0.0.1:8000` behind Nginx |
| Public edge | `32.237.22.143` (`ec2-32-237-22-143.ap-southeast-2.compute.amazonaws.com`) |
| DNS host | Hostinger parking: `ns1.dns-parking.com`, `ns2.dns-parking.com` |
| Apex | `A applyxai.com → 32.237.22.143` |
| www | `CNAME www.applyxai.com → applyxai.com` |
| Mail | `MX mx1.hostinger.com`, `MX mx2.hostinger.com`; SPF TXT remains |
| Wildcard | `probe-phase6.applyxai.com` did not resolve |
| `api.applyxai.com` | did not resolve |
| TLS | Certbot HTTP-01 for `applyxai.com` and `www.applyxai.com` only, files under `/etc/letsencrypt/live/applyxai.com/` |
| HSTS | `max-age=31536000; includeSubDomains` in `scripts/nginx/applyxai-security-headers.conf` |
| Credentials | No Hostinger DNS API token and no ACME DNS-01 credential in the repo or `.env.example` |
| Live TLS from this workstation | TCP/443 to `32.237.22.143` timed out, so the installed chain was not re-read |

## DNS change, when credentials exist

In the Hostinger zone, add one record and leave the others in place:

- Name: `*`
- Type: `A`
- Value: `32.237.22.143`

Do not edit the apex `A`, the `www` CNAME, the MX records, or the SPF TXT. Do not add a second A record for `*`. A wildcard will also answer reserved names such as `api.applyxai.com`. Those names stay off the Nginx allowlist, so they are not proxied as tenants.

Custom apex domains use `A` and `AAAA` to the same edge addresses. Do not replace their MX with a CNAME. Custom subdomains use a CNAME to `applyxai.com`. Ownership remains the existing `_applyxai-verification` TXT check. An address record alone does not verify or activate a domain.

Set `EDGE_IPV4=32.237.22.143` only after that address is still the edge. Leave `DNS_PROVIDER=none` until a publisher is configured. The default publisher raises `DNS_PROVIDER_NOT_CONFIGURED` and writes nothing.

## Wildcard certificate

Issue a separate certificate with DNS-01. HTTP-01 cannot cover `*.applyxai.com`.

```bash
sudo certbot certonly --manual --preferred-challenges dns-01 \
  -d applyxai.com -d '*.applyxai.com' \
  --cert-name applyxai.com-wildcard \
  --email "$CERTBOT_EMAIL" --agree-tos --no-eff-email
```

Store the new files under `/etc/letsencrypt/live/applyxai.com-wildcard/`. Do not replace `/etc/letsencrypt/live/applyxai.com/`, which is the working apex certificate. Keep the private key mode `0640` and owned by root. Do not copy it into the repo, the database, or logs.

Confirm the certificate before any public subdomain:

```bash
sudo openssl x509 -in /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem -noout -ext subjectAltName -dates
echo | openssl s_client -connect applyxai.com:443 -servername abc.applyxai.com -showcerts
```

The name list must include `*.applyxai.com` and `applyxai.com`. Renewal stays on `certbot.timer` or a deploy hook that runs `certbot renew` and then `nginx -t && systemctl reload nginx`. A failed renewal must leave the previous files in place.

HSTS already includes subdomains. Do not serve a public `*.applyxai.com` vhost, and do not remove `includeSubDomains`, until that certificate is installed and the command above succeeds.

## Proxy

Render the wildcard block only after the certificate check. The application route `POST /api/admin/edge/install-check` returns `WILDCARD_CERTIFICATE_REQUIRED` until that gate is changed. Unknown names use `default_server` and are not proxied. The allowlist is exact hostnames from `allowlist()`, not `*.applyxai.com`.

Uvicorn, behind this one Nginx host:

```bash
uvicorn backend.app.main:app --proxy-headers --forwarded-allow-ips 127.0.0.1
```

`TRUSTED_PROXY_IPS=*` is rejected in production. The API does not read a client-supplied `X-Forwarded-Host`. Port 8000 stays on loopback.

## Rollback

1. Restore the previous `/etc/nginx/sites-available/applyxai` from the apex file in git.
2. `sudo nginx -t && sudo systemctl reload nginx`.
3. Leave the wildcard certificate on disk, but remove the wildcard server from the enabled site.
4. Delete only the new `*` DNS record if it was added. Do not delete apex, www, MX, or SPF.
5. Set `EDGE_IPV4` empty again so a DNS answer cannot mark routing ready.

## Emergency certificate replacement

Keep serving the previous full chain if it is still valid. Issue a new certificate into a new certbot name, point Nginx at it only after `nginx -t`, and reload. If the apex certificate is the one that failed, rerun `scripts/setup_ssl.sh` for `applyxai.com` and `www.applyxai.com` only. That script does not request a wildcard.
