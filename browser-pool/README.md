# Browser pool

Central Docker browser for guest-apply / authorized portal apply.

- Image: `ghcr.io/browserless/chromium:latest` (no custom build).
- Internal only: CDP exposed on the compose `internal` network, never published to host.
- Health: `curl http://localhost:9222/` from inside a container on the same network.
- Scale: `docker compose -f docker-compose.browser.yml up -d --scale browser-pool=2`
- API enables it with `BROWSER_CDP_ENDPOINT=http://browser-pool:3000`.
- `playwright_runtime.py` calls `chromium.connect('ws://browser-pool:3000/playwright/chromium')` when the endpoint is set, otherwise it launches a local Chromium (dev/mock).
