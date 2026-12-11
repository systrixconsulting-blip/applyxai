#!/usr/bin/env bash
# Optional cleanup hint after DNS-01 succeeds.
set -euo pipefail
echo "You may remove the Hostinger TXT _acme-challenge after certificate issuance succeeds."
rm -f /tmp/applyxai-acme-dns-value.txt
exit 0
