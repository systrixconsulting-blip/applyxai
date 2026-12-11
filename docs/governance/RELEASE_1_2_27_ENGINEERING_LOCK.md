# ApplyX AI 1.2.27 — engineering lock

**Date:** 2026-12-08  
**VERSION:** `1.2.27` (locked — no bump)  
**Alembic head:** `0081`  
**Authority:** Engineering freeze for scoped CONDITIONAL GO package  

## Locked artifacts

| Artifact | Value |
|----------|--------|
| Repo root `VERSION` | `1.2.27` |
| `agent/VERSION.txt` | `1.2.27` (aligned) |
| `desktop/package.json` / `productVersion.ts` | `1.2.27` |
| Python deps | `requirements.lock` (pip freeze of local venv) |
| Alembic | through `0081` (OD-18 suppression/map + OD-17 outbox) |

## Fail-closed posture (unchanged)

- Monetization catalogue / checkout v2: **OFF** until Form F  
- `ALLOW_LIVE_EXTERNAL_ACTIONS`: **OFF**  
- Live signup / destination Playwright: **OFF**  
- MP-MON-12 / MP-MON-03: **CLOSED — OUT OF SCOPE**  

## Engineering complete (this lock)

- Code-completable product gaps closed  
- OD-17 outbox + OD-18 suppression + CRM map scaffold  
- Candidate/institute/partner panel honesty + Vitest gaps closed  
- Pending inventory reduced to **third-party API** + **human Forms A–F** only  

## Not included in this lock

- Wet-ink Forms A–F (owner)  
- Production secrets / live PSP / IMAP / ACME / live apply flags  
- Remote git push / hosted deploy authorization  
- VERSION bump to 1.3.0  

## Distribution

Complete source zip (secrets and local junk excluded): see `dist/ApplyXAI-1.2.27-complete.zip` after packaging script run.
