"""Prepared edge configuration. Nothing in this module reloads a live proxy.

``scripts/update_server.sh`` installs ``scripts/nginx/applyxai.conf``, and copies
``scripts/nginx/applyxai-edge.conf`` when that edge site is already enabled.
The wildcard server is rendered here and is installable only after a wildcard
certificate has been observed. HSTS is not changed.
"""

from __future__ import annotations

from backend.app.core.errors import AppError
from backend.app.services.domain_names import normalize_hostname

_HSTS = 'add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;'


def allowlist(hostnames: list[str]) -> str:
    """Exact nginx map entries. A wildcard or reserved platform name is rejected."""
    lines = []
    for raw in hostnames:
        normalized = normalize_hostname(raw)
        lines.append(f"{normalized.hostname} 1;")
    return "\n".join(lines) + ("\n" if lines else "")


def render(*, wildcard_certificate_ready: bool) -> str:
    wildcard = ""
    if wildcard_certificate_ready:
        wildcard = """
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;
    server_name *.applyxai.com;

    ssl_certificate /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/applyxai.com-wildcard/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;

    # Reserved labels are not campus tenants. Unknown campus hosts reach the app.
    # Prefer 404 over 444 — 444 becomes ERR_HTTP2_PROTOCOL_ERROR in browsers.
    if ($applyxai_reserved_host = 1) {
        return 404;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        root /home/ubuntu/applyxai/frontend/dist;
        try_files $uri $uri/ /index.html;
    }
}
"""
    return f"""# Prepared ApplyXAI edge. Do not install this over scripts/nginx/applyxai.conf
# until a wildcard certificate for *.applyxai.com is issued, installed, and renewable.
# HSTS includeSubDomains stays in the apex snippet.

map $host $applyxai_reserved_host {{
    default 0;
    ~^(api|admin|app|www|mail|smtp|ns|status|static|assets|cdn|auth|login|support|billing|partner|partners|internal|agent|wildcard|localhost)\\.applyxai\\.com$ 1;
}}

server {{
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 444;
}}

server {{
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name _;
    ssl_reject_handshake on;
}}
{wildcard}
# Apex and www stay in scripts/nginx/applyxai.conf:
# server_name applyxai.com www.applyxai.com;
# {_HSTS}
# Origin remains http://127.0.0.1:8000 and is not published.
"""


def assert_installable(*, wildcard_certificate_ready: bool) -> None:
    if not wildcard_certificate_ready:
        raise AppError(
            "WILDCARD_CERTIFICATE_REQUIRED",
            "Public institute subdomains stay disabled until the wildcard certificate is installed and verified.",
            409,
        )
