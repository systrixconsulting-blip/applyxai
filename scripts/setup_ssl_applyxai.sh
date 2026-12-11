#!/bin/bash
set -eu
DOMAIN=applyxai.com
sudo apt-get update -y
sudo apt-get install -y certbot python3-certbot-nginx

sudo tee /etc/nginx/sites-available/applyxai >/dev/null <<EOF
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name ${DOMAIN} www.${DOMAIN} 52.63.211.116 _;
    client_max_body_size 20m;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 120s;
    }

    location / {
        root /home/ubuntu/applyxai/frontend/dist;
        try_files \$uri \$uri/ /index.html;
    }
}
EOF
sudo ln -sfn /etc/nginx/sites-available/applyxai /etc/nginx/sites-enabled/applyxai
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

# Apex only first (www may not have DNS yet)
if ! sudo certbot --nginx -d "${DOMAIN}" \
  --non-interactive --agree-tos --register-unsafely-without-email --redirect; then
  echo "CERTBOT_FAILED"
  exit 1
fi

cd /home/ubuntu/applyxai
python3 - <<'PY'
from pathlib import Path
p = Path(".env")
text = p.read_text(encoding="utf-8")
repl = {
    "FRONTEND_URL": "https://applyxai.com",
    "CORS_ORIGINS": "https://applyxai.com,https://www.applyxai.com",
    "COOKIE_SECURE": "true",
    "PLATFORM_ZONE": "applyxai.com",
}
lines = []
seen = set()
for line in text.splitlines():
    if not line or line.startswith("#") or "=" not in line:
        lines.append(line)
        continue
    k = line.split("=", 1)[0]
    if k in repl:
        lines.append(f"{k}={repl[k]}")
        seen.add(k)
    else:
        lines.append(line)
for k, v in repl.items():
    if k not in seen:
        lines.append(f"{k}={v}")
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("env_updated")
PY

sudo systemctl restart applyxai-backend
sleep 2
sudo systemctl reload nginx
curl -sS -o /dev/null -w "https=%{http_code}\n" https://applyxai.com/ || true
curl -sS -o /dev/null -w "https_api=%{http_code}\n" https://applyxai.com/api/health || true
echo SSL_DONE
