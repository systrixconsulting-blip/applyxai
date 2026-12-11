#!/usr/bin/env bash
# Bootstrap ApplyXAI on a fresh Ubuntu EC2 (Postgres + Redis + API + Celery + Nginx).
# Safe to re-run. Uses APP_ENV=staging until a real HTTPS domain is configured.
set -eu

APP_DIR="/home/ubuntu/applyxai"
EIP="${APPLYXAI_PUBLIC_HOST:-52.63.211.116}"
export DEBIAN_FRONTEND=noninteractive

cd "$APP_DIR"
mkdir -p storage logs frontend/dist

echo "==> Installing system packages"
sudo apt-get update -y
sudo apt-get install -y \
  python3 python3-venv python3-pip python3-dev build-essential \
  postgresql postgresql-contrib redis-server nginx curl git \
  libpq-dev pkg-config

# Node 20 for frontend build
if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

echo "==> Configuring PostgreSQL"
sudo systemctl enable --now postgresql
DB_PASS="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='applyxai'" | grep -q 1; then
  sudo -u postgres psql -c "CREATE USER applyxai WITH PASSWORD '${DB_PASS}';"
else
  sudo -u postgres psql -c "ALTER USER applyxai WITH PASSWORD '${DB_PASS}';"
fi
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='applyxai'" | grep -q 1; then
  sudo -u postgres psql -c "CREATE DATABASE applyxai OWNER applyxai;"
fi
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE applyxai TO applyxai;"
# Postgres 15+ schema privileges
sudo -u postgres psql -d applyxai -c "GRANT ALL ON SCHEMA public TO applyxai;" || true

echo "==> Configuring Redis"
sudo systemctl enable --now redis-server
# Bind localhost only (default on Ubuntu is usually fine)
sudo sed -i 's/^supervised no/supervised systemd/' /etc/redis/redis.conf || true
sudo systemctl restart redis-server

echo "==> Writing .env"
SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
WA_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"

# Keep DB password if .env already has a working DATABASE_URL with applyxai user
if [[ -f .env ]] && grep -q "postgresql+psycopg://applyxai:" .env; then
  EXISTING_PASS="$(python3 - <<'PY'
import re
from pathlib import Path
text = Path(".env").read_text(encoding="utf-8", errors="ignore")
m = re.search(r"DATABASE_URL=postgresql\+psycopg://applyxai:([^@]+)@", text)
print(m.group(1) if m else "")
PY
)"
  if [[ -n "${EXISTING_PASS}" && "${EXISTING_PASS}" != "CHANGE_ME" ]]; then
    DB_PASS="${EXISTING_PASS}"
    sudo -u postgres psql -c "ALTER USER applyxai WITH PASSWORD '${DB_PASS}';"
  fi
fi

cat > .env <<EOF
# development until a real HTTPS domain is pointed here (production requires https CORS).
APP_ENV=development
PLATFORM_ZONE=applyxai.local
AUTO_INSTITUTE_SUBDOMAIN=false
TENANT_ENFORCEMENT=false

SECRET_KEY=${SECRET_KEY}
JWT_SECRET=${JWT_SECRET}
WHATSAPP_BRIDGE_SECRET=${WA_SECRET}

DATABASE_URL=postgresql+psycopg://applyxai:${DB_PASS}@127.0.0.1:5432/applyxai
REDIS_URL=redis://127.0.0.1:6379/0
RATE_LIMIT_STORAGE_URL=redis://127.0.0.1:6379/1
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1
CELERY_QUEUE_NAME=applyxai.ec2
DATABASE_ECHO=false

COOKIE_SECURE=false
CORS_ORIGINS=http://${EIP},https://${EIP}
TRUSTED_PROXY_IPS=127.0.0.1,::1
FRONTEND_URL=http://${EIP}

JOB_DISCOVERY_ENABLED=false
TELEGRAM_JOB_DISCOVERY_ENABLED=false
DESTINATION_INTEGRATIONS_ENABLED=false
PLAYWRIGHT_RUNTIME_ENABLED=false
JOB_SIGNUP_AUTOMATION_ENABLED=false
ALLOW_LIVE_EXTERNAL_ACTIONS=false
ENABLE_NAUKRI=false
BROWSER_WORKERS_ENABLED=false

ENABLE_MONETIZATION_CATALOGUE=false
ENABLE_MONETIZATION_CHECKOUT_V2=false
PAYMENT_DEV_INSTANT_CHECKOUT=false
PAYMENT_PROVIDER=null

SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=noreply@applyxai.com
EOF
chmod 600 .env

echo "==> Python venv + deps"
if [[ ! -d venv ]]; then
  python3 -m venv venv
fi
./venv/bin/pip install -U pip wheel
./venv/bin/pip install -r requirements.lock || ./venv/bin/pip install -r requirements.txt -r backend/requirements.txt

echo "==> Migrations"
./venv/bin/alembic -c backend/alembic.ini upgrade head

echo "==> Frontend build"
cd frontend
if [[ -f package-lock.json ]]; then
  npm ci
else
  npm install
fi
VITE_PLATFORM_ZONE="${VITE_PLATFORM_ZONE:-applyxai.com}" npm run build
cd ..

echo "==> Systemd units"
sudo tee /etc/systemd/system/applyxai-backend.service >/dev/null <<'UNIT'
[Unit]
Description=ApplyXAI API (uvicorn)
After=network.target postgresql.service redis-server.service
Wants=postgresql.service redis-server.service

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/applyxai
EnvironmentFile=/home/ubuntu/applyxai/.env
Environment=PATH=/home/ubuntu/applyxai/venv/bin
ExecStart=/home/ubuntu/applyxai/venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

sudo tee /etc/systemd/system/applyxai-celery.service >/dev/null <<'UNIT'
[Unit]
Description=ApplyXAI Celery worker and beat
After=network.target redis-server.service postgresql.service applyxai-backend.service
Wants=redis-server.service postgresql.service

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/applyxai
EnvironmentFile=/home/ubuntu/applyxai/.env
Environment=PATH=/home/ubuntu/applyxai/venv/bin
ExecStart=/home/ubuntu/applyxai/venv/bin/celery -A backend.app.worker worker --beat --loglevel=info
Restart=always
RestartSec=15

[Install]
WantedBy=multi-user.target
UNIT

echo "==> Nginx (HTTP on Elastic IP until domain TLS)"
sudo mkdir -p /etc/nginx/snippets
if [[ -f scripts/nginx/applyxai-security-headers.conf ]]; then
  sudo cp scripts/nginx/applyxai-security-headers.conf /etc/nginx/snippets/applyxai-security-headers.conf
else
  echo '# placeholder' | sudo tee /etc/nginx/snippets/applyxai-security-headers.conf >/dev/null
fi

sudo tee /etc/nginx/sites-available/applyxai >/dev/null <<EOF
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name ${EIP} _;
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
sudo systemctl enable --now nginx
sudo systemctl reload nginx

echo "==> Start app services"
sudo systemctl daemon-reload
sudo systemctl enable applyxai-backend applyxai-celery
sudo systemctl restart applyxai-backend
sleep 3
sudo systemctl restart applyxai-celery

echo "==> Status"
sudo systemctl is-active applyxai-backend applyxai-celery nginx postgresql redis-server || true
curl -sS -o /tmp/health.json -w "health_http=%{http_code}\n" http://127.0.0.1:8000/api/health || true
head -c 400 /tmp/health.json; echo
curl -sS -o /dev/null -w "public_http=%{http_code}\n" "http://127.0.0.1/" || true

echo "BOOTSTRAP_OK host=http://${EIP}"
