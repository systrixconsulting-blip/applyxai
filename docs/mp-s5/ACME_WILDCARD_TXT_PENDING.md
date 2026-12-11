# Wildcard TLS — complete

Wildcard certificate `applyxai.com-wildcard` is issued (SAN `*.applyxai.com` + `applyxai.com`). Nginx edge site `applyxai-edge` is enabled with host allowlist. `WILDCARD_EDGE_READY=true`.

You may remove the Hostinger TXT `_acme-challenge` used for issuance when convenient. Leave MX/SPF and apex/`*` A records alone.

Optional remaining: custom-domain go-live on a domain you control (TXT + A/CNAME → Check DNS / Go live). Keep `TENANT_ENFORCEMENT=false` until that passes.
