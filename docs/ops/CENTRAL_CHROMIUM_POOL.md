# Central Chromium pool (CDP)

Server apply uses Playwright. Empty `BROWSER_CDP_ENDPOINT` launches local Chromium in the API/worker process.

## Shared pool

Set:

```env
BROWSER_CDP_ENDPOINT=http://browser-pool:3000
BROWSER_POOL_MAX_CONTEXTS=25
BROWSER_WORKERS_ENABLED=true
PLAYWRIGHT_RUNTIME_ENABLED=true
ALLOW_LIVE_EXTERNAL_ACTIONS=true
```

One isolated browser context per execution/candidate. Do not share cookies across candidates.

## Health

Admin → Settings → Operations → Central Chromium / Playwright, or `GET /api/admin/workers` (`playwright` block).
