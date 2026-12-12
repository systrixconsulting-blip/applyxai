# Soft-launch 1.3.0 — posture and waivers

**Date:** 2026-12-12  
**Release:** 1.3.0 · Alembic head **0089**  
**Host:** applyxai.com (EC2)

## Posture

| Area | State |
|------|--------|
| Candidate browse / brief / catalogue match / daily career apply | **ON** |
| Live stack (`ALLOW_LIVE_EXTERNAL_ACTIONS` + Playwright + destinations + signup + browser workers + discovery) | **ON** (coherent) |
| Monetization catalogue + checkout v2 | **OFF** (`PAYMENT_PROVIDER=null`) |
| AI workforce / ApplyX Connect / Naukri force-enable | **OFF** |
| Desktop Windows installer | **ON** (`dist/ApplyXAI-Desktop-Setup.exe`, agent-release `1.3.0`) |
| Android app | **Coming soon** (no APK) |
| `APP_ENV` | **production** |

## Form F (monetization)

**DEFER** — no paid catalogue/checkout in this soft-launch. Revisit when Form F = APPROVE and live PSP keys are configured.

## Soft-launch waivers

| Item | Decision |
|------|----------|
| **SMTP / SPF-DKIM-DMARC** | `SMTP_HOST` empty on host at soft-launch. Transactional email may be incomplete until Admin SMTP + DNS auth are configured. Soft-launch proceeds with waiver; configure before inviting large cohorts. |
| **Authenticode (desktop)** | Soft-launch may ship unsigned (SmartScreen warn). Signing pipeline ready: set `CSC_LINK` + `CSC_KEY_PASSWORD`, then `.\scripts\build_desktop.ps1 -Release` and `.\scripts\verify_authenticode.ps1`. See [AUTHENTICODE.md](./AUTHENTICODE.md). |
| **Razorpay / RazorpayX / WhatsApp Cloud** | Deferred with monetization / outreach scale-up. |

ClamAV is **not** waived — see ops confirmed below.

## Ops confirmed at soft-launch

- Redis rate limits: `RATE_LIMIT_STORAGE_URL=redis://127.0.0.1:6379/1`
- `applyxai-backend` + `applyxai-celery` active
- Alembic **0089**
- Daily `applyxai-backup.timer` enabled (03:15 UTC)
- Health: `env=production`, `version=1.3.0`
- Agent release: `1.3.0` → `/api/automation/desktop-agent/download`
- ClamAV: `clamav-daemon` active; resume malware scan ON

## Supersedes

Older 1.2.27 “live apply OFF” CONDITIONAL GO checklists do **not** block this soft-launch. Career automation is in-scope for 1.3.0 soft-live.
