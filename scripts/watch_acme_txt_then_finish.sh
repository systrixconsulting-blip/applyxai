#!/usr/bin/env bash
# On EC2: wait until public DNS shows the current ACME TXT, then finish wildcard edge.
# If certbot is still running, just wait for it. If it already failed, re-run install.
set -euo pipefail
APP_DIR="${APP_DIR:-/home/ubuntu/applyxai}"
VALUE_FILE=/tmp/applyxai-acme-dns-value.txt
LOG=/tmp/watch-acme-finish.log
exec > >(tee -a "$LOG") 2>&1

want=""
if [[ -f "$VALUE_FILE" ]]; then
  want=$(tr -d '\r\n' < "$VALUE_FILE")
fi

echo "Watching for TXT _acme-challenge.applyxai.com = ${want:-<none yet>}"
for i in $(seq 1 240); do
  if [[ -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
    echo "Certificate already present."
    break
  fi
  if [[ -n "$want" ]]; then
    if dig +short TXT _acme-challenge.applyxai.com @8.8.8.8 | grep -F "$want" >/dev/null 2>&1; then
      echo "TXT matched at attempt $i"
      break
    fi
  fi
  # Refresh want if certbot rewrote it
  if [[ -f "$VALUE_FILE" ]]; then
    want=$(tr -d '\r\n' < "$VALUE_FILE")
  fi
  sleep 15
done

if [[ -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
  bash "$APP_DIR/scripts/wait_acme_and_finish_edge.sh"
  exit 0
fi

if pgrep -f 'certbot.*applyxai.com-wildcard' >/dev/null 2>&1; then
  echo "Certbot still running after TXT wait window; waiting for it to finish..."
  for _ in $(seq 1 80); do
    if [[ -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
      bash "$APP_DIR/scripts/wait_acme_and_finish_edge.sh"
      exit 0
    fi
    pgrep -f 'certbot.*applyxai.com-wildcard' >/dev/null 2>&1 || break
    sleep 15
  done
fi

if [[ -f /etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem ]]; then
  bash "$APP_DIR/scripts/wait_acme_and_finish_edge.sh"
  exit 0
fi

echo "Re-running install_wildcard_edge.sh (certbot may have timed out earlier)"
bash "$APP_DIR/scripts/install_wildcard_edge.sh"
bash "$APP_DIR/scripts/wait_acme_and_finish_edge.sh"
