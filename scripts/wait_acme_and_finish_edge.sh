#!/usr/bin/env bash
# Resume/finish wildcard edge after Hostinger TXT is published.
# Safe to re-run: skips certbot if applyxai.com-wildcard already exists.
set -euo pipefail
APP_DIR="${APP_DIR:-/home/ubuntu/applyxai}"
EMAIL="${CERTBOT_EMAIL:-ops@applyxai.com}"
cd "$APP_DIR"

if [[ ! -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
  echo "==> Waiting for existing install_wildcard_edge.sh / certbot, or issuing now"
  if pgrep -f 'certbot.*applyxai.com-wildcard' >/dev/null 2>&1; then
    echo "Certbot already running; waiting up to 25 minutes..."
    for _ in $(seq 1 100); do
      if [[ -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
        break
      fi
      sleep 15
    done
  else
    bash "$APP_DIR/scripts/install_wildcard_edge.sh"
  fi
fi

if [[ ! -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
  echo "Wildcard certificate still missing." >&2
  exit 1
fi

sudo mkdir -p /etc/nginx/snippets /etc/nginx/sites-available/applyxai-custom /var/www/certbot
if [[ ! -f /etc/nginx/snippets/applyxai-host-allowlist.conf ]]; then
  echo '# Managed by ApplyXAI' | sudo tee /etc/nginx/snippets/applyxai-host-allowlist.conf >/dev/null
fi
echo 'include /etc/nginx/sites-available/applyxai-custom/*.conf;' | sudo tee /etc/nginx/sites-enabled/applyxai-custom-include >/dev/null
sudo cp "$APP_DIR/scripts/nginx/applyxai-edge.conf" /etc/nginx/sites-available/applyxai-edge
sudo ln -sfn /etc/nginx/sites-available/applyxai-edge /etc/nginx/sites-enabled/applyxai-edge
sudo nginx -t
sudo systemctl reload nginx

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
print("WILDCARD_EDGE_READY=true")
PY

cd "$APP_DIR"
./venv/bin/python scripts/backfill_institute_subdomains.py || true
sudo systemctl restart applyxai-backend.service || true
echo "==> Edge finish complete"
