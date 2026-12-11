# Staging checklist — 1.3.0 Telegram + interval discovery

Flags stay **OFF** in production until this passes.

## Pre-flight

- [ ] Migrate to revision `0082`
- [ ] `pip install telethon qrcode`
- [ ] Set `TELEGRAM_API_ID` + `TELEGRAM_API_HASH` (my.telegram.org)
- [ ] Optional: `TELEGRAM_BOT_TOKEN`
- [ ] Set `JOB_DISCOVERY_ENABLED=true` and `TELEGRAM_JOB_DISCOVERY_ENABLED=true` in staging only
- [ ] Celery worker + beat running (discover-jobs 15m; telegram-dialog-sync 15m; telegram-channel-updates 2m)

## Account + channels

- [ ] Admin → Job sources → Connect Telegram account → Show QR → scan on phone
- [ ] Sync channels & groups → JobSources created (disabled by default)
- [ ] Enable 5–10 job-related sources; set 1–2 to crawl tier **hot**
- [ ] Join a new channel on the phone → sync again (or wait for beat) → new source appears

## Verify

- [ ] Portals → Telegram job channels lists sources
- [ ] Telegram sync / wait for beat → posts appear / jobs land in Admin → Jobs
- [ ] Agent catalogue search can match a Telegram-origin job
- [ ] Non-job chatter posts marked rejected (no catalogue spam)
- [ ] Disable flags → discovery stops (fail-closed)

## Rollback

- Set both discovery flags to `false`; leave schema in place.
