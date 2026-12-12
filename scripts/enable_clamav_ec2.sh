#!/usr/bin/env bash
set -eu
cd /home/ubuntu/applyxai

echo "=== Install ClamAV ==="
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update -qq
sudo apt-get install -y -qq clamav clamav-daemon clamav-freshclam

echo "=== Configure clamd TCP 127.0.0.1:3310 ==="
# Stop while we edit configs / update DB
sudo systemctl stop clamav-daemon 2>/dev/null || true
sudo systemctl stop clamav-freshclam 2>/dev/null || true

# Ensure TCP listening for the API (INSTREAM)
if sudo grep -qE '^TCPSocket' /etc/clamav/clamd.conf; then
  sudo sed -i 's/^#\?TCPSocket.*/TCPSocket 3310/' /etc/clamav/clamd.conf
else
  echo 'TCPSocket 3310' | sudo tee -a /etc/clamav/clamd.conf >/dev/null
fi
if sudo grep -qE '^TCPAddr' /etc/clamav/clamd.conf; then
  sudo sed -i 's/^#\?TCPAddr.*/TCPAddr 127.0.0.1/' /etc/clamav/clamd.conf
else
  echo 'TCPAddr 127.0.0.1' | sudo tee -a /etc/clamav/clamd.conf >/dev/null
fi
# Allow scan of streamed content
sudo sed -i 's/^Example/#Example/' /etc/clamav/clamd.conf || true
sudo sed -i 's/^Example/#Example/' /etc/clamav/freshclam.conf || true

echo "=== Update virus DB (freshclam) ==="
# Avoid lock conflicts
sudo rm -f /var/log/clamav/freshclam.log.lock /var/lib/clamav/*.tmp 2>/dev/null || true
sudo freshclam || sudo freshclam || true

echo "=== Start services ==="
sudo systemctl enable clamav-freshclam clamav-daemon
sudo systemctl restart clamav-freshclam
sleep 2
sudo systemctl restart clamav-daemon
sleep 3
systemctl is-active clamav-daemon || (journalctl -u clamav-daemon -n 40 --no-pager; exit 1)

echo "=== PING clamd ==="
python3 - <<'PY'
import socket
s = socket.create_connection(("127.0.0.1", 3310), timeout=10)
s.sendall(b"zPING\0")
print(s.recv(64).decode())
s.close()
PY

echo "=== Patch .env CLAMAV_* ==="
cp -a .env ".env.bak.clamav.$(date +%Y%m%d%H%M%S)"
python3 <<'PY'
from pathlib import Path
path = Path(".env")
lines = path.read_text().splitlines()
wanted = {
    "CLAMAV_HOST": "127.0.0.1",
    "CLAMAV_PORT": "3310",
    "CLAMAV_SCAN_TIMEOUT_SEC": "30",
}
seen = set()
out = []
for line in lines:
    s = line.strip()
    if not s or s.startswith("#") or "=" not in s:
        out.append(line)
        continue
    k = s.split("=", 1)[0].strip()
    if k in wanted:
        out.append(f"{k}={wanted[k]}")
        seen.add(k)
    else:
        out.append(line)
for k, v in wanted.items():
    if k not in seen:
        out.append(f"{k}={v}")
path.write_text("\n".join(out) + "\n")
print("set", wanted)
PY
grep -E '^CLAMAV_' .env

echo "=== Restart API ==="
sudo systemctl restart applyxai-backend
sleep 4
systemctl is-active applyxai-backend
curl -sS http://127.0.0.1:8000/api/health
echo
