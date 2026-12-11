#!/usr/bin/env bash
# Install wildcard TLS + nginx edge for *.applyxai.com on the EC2 host.
# Run as ubuntu with passwordless sudo for nginx/certbot.
set -euo pipefail
APP_DIR="${APP_DIR:-/home/ubuntu/applyxai}"
EMAIL="${CERTBOT_EMAIL:-ops@applyxai.com}"
cd "$APP_DIR"

echo "==> Issuing wildcard certificate (add Hostinger TXT when /tmp/applyxai-acme-dns-challenge.txt appears)"
chmod +x scripts/certbot_dns01_auth_hook.sh scripts/certbot_dns01_cleanup_hook.sh
sudo mkdir -p /var/www/certbot
sudo certbot certonly --manual --preferred-challenges dns-01 \
  --manual-auth-hook "$APP_DIR/scripts/certbot_dns01_auth_hook.sh" \
  --manual-cleanup-hook "$APP_DIR/scripts/certbot_dns01_cleanup_hook.sh" \
  -d applyxai.com -d '*.applyxai.com' \
  --cert-name applyxai.com-wildcard \
  --agree-tos --email "$EMAIL" --no-eff-email

echo "==> Allowlist snippet + custom vhost dir"
sudo mkdir -p /etc/nginx/snippets /etc/nginx/sites-available/applyxai-custom /var/www/certbot
if [[ ! -f /etc/nginx/snippets/applyxai-host-allowlist.conf ]]; then
  echo '# Managed by ApplyXAI' | sudo tee /etc/nginx/snippets/applyxai-host-allowlist.conf >/dev/null
fi
echo 'include /etc/nginx/sites-available/applyxai-custom/*.conf;' | sudo tee /etc/nginx/sites-enabled/applyxai-custom-include >/dev/null

echo "==> Install edge site"
sudo cp "$APP_DIR/scripts/nginx/applyxai-edge.conf" /etc/nginx/sites-available/applyxai-edge
sudo ln -sfn /etc/nginx/sites-available/applyxai-edge /etc/nginx/sites-enabled/applyxai-edge
sudo nginx -t
sudo systemctl reload nginx

# Flip app flags
python3 - <<'PY'
from pathlib import Path
path = Path("/home/ubuntu/applyxai/.env")
text = path.read_text(encoding="utf-8") if path.exists() else ""
updates = {
    "WILDCARD_EDGE_READY": "true",
    "EDGE_CERTBOT_ENABLED": "true",
    "EDGE_IPV4": "52.63.211.116",
    "AUTO_INSTITUTE_SUBDOMAIN": "true",
    "PLATFORM_ZONE": "applyxai.com",
}
lines = text.splitlines()
seen = set()
out = []
for line in lines:
    if not line or line.lstrip().startswith("#") or "=" not in line:
        out.append(line)
        continue
    key = line.split("=", 1)[0].strip()
    if key in updates:
        out.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        out.append(line)
for key, value in updates.items():
    if key not in seen:
        out.append(f"{key}={value}")
path.write_text("\n".join(out) + "\n", encoding="utf-8")
print("Updated .env flags:", ", ".join(updates))
PY
sudo systemctl restart applyxai-backend.service || true

echo "==> Done. WILDCARD_EDGE_READY=true"
