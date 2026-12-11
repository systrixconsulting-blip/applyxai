#!/usr/bin/env bash
# Certbot manual DNS-01 auth hook: write the TXT value and wait until public DNS sees it.
set -euo pipefail
CHALLENGE_HOST="_acme-challenge.applyxai.com"
OUT="/tmp/applyxai-acme-dns-challenge.txt"
{
  echo "HOSTINGER DNS — add this TXT record, then wait (do not delete until certbot finishes):"
  echo "  Type: TXT"
  echo "  Name: _acme-challenge"
  echo "  Content: ${CERTBOT_VALIDATION}"
  echo "  Full host: ${CHALLENGE_HOST}"
  echo "Issued at: $(date -Is)"
} | tee "$OUT"
echo "$CERTBOT_VALIDATION" > /tmp/applyxai-acme-dns-value.txt

echo "Waiting for TXT ${CHALLENGE_HOST} to publish (checking every 15s, up to 30 min)..."
for _ in $(seq 1 120); do
  if dig +short TXT "$CHALLENGE_HOST" @8.8.8.8 | grep -F "\"${CERTBOT_VALIDATION}\"" >/dev/null 2>&1 \
    || dig +short TXT "$CHALLENGE_HOST" | grep -F "\"${CERTBOT_VALIDATION}\"" >/dev/null 2>&1 \
    || dig +short TXT "$CHALLENGE_HOST" @8.8.8.8 | grep -F "${CERTBOT_VALIDATION}" >/dev/null 2>&1; then
    echo "TXT found. Waiting 30s for propagation..."
    sleep 30
    exit 0
  fi
  sleep 15
done
echo "Timed out waiting for TXT ${CHALLENGE_HOST}" >&2
exit 1
