# ApplyX AI 1.3.0 — Interval discovery + Telegram job sources

**VERSION:** `1.3.0`  
**Status:** Implemented (flags fail-closed OFF by default)

## Scope

- Tiered rotating crawl for enabled `JobSource` rows (`hot` 3h / `normal` 24h / `quiet` 7d / `paused`).
- Celery beat every **15 minutes**; each tick processes a **due batch** (`JOB_DISCOVERY_BATCH_SIZE`, default 100).
- Telegram channels/groups as `access_method=telegram_channel`.
- **Admin Telegram QR login** (Telethon): sync all joined channels/groups into JobSources; periodic re-sync for future joins.
- Optional Bot API inbound posts (`TELEGRAM_BOT_TOKEN`).
- Posts land in `telegram_channel_posts`, then discovery ingests into the shared **jobs catalogue** (Admin → Jobs).
- Internal agent search uses the catalogue; it does **not** live-scrape Telegram on each search.

## Out of scope

- Candidate WhatsApp apply
- Auto-enable all synced chats in production without review (default: synced sources disabled until enabled)

## Flags / config

| Flag | Default | Role |
|------|---------|------|
| `JOB_DISCOVERY_ENABLED` | `false` | Master discovery switch |
| `TELEGRAM_JOB_DISCOVERY_ENABLED` | `false` | Telegram adapter + updates drain + dialog sync task |
| `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` | empty | Required for QR account login ([my.telegram.org](https://my.telegram.org)) |
| `TELEGRAM_AUTO_ENABLE_SYNCED_CHANNELS` | `false` | Auto-enable newly synced sources |
| `TELEGRAM_DIALOG_SYNC_SECONDS` | `900` | Beat interval for membership re-scan |
| `TELEGRAM_BOT_TOKEN` | empty | Optional Bot API |
| `JOB_DISCOVERY_BATCH_SIZE` | `100` | Max sources per tick |

## Ops notes

1. `pip install telethon qrcode` (see `backend/requirements.txt`).
2. Set `TELEGRAM_API_ID` + `TELEGRAM_API_HASH`.
3. Admin → Job sources → **Connect Telegram account** → Show QR → scan on phone.
4. **Sync channels & groups** (or wait for beat) → sources appear (approved, disabled by default).
5. Enable desired sources; turn on `JOB_DISCOVERY_ENABLED` + `TELEGRAM_JOB_DISCOVERY_ENABLED`.
6. Staging checklist: [`V1_3_0_STAGING_CHECKLIST_TELEGRAM_DISCOVERY.md`](./V1_3_0_STAGING_CHECKLIST_TELEGRAM_DISCOVERY.md).

## Yield heuristic

After each run: bump `last_yield_score` when jobs discovered; after consecutive zero-yield runs, demote `hot → normal → quiet` (never auto-pause).
