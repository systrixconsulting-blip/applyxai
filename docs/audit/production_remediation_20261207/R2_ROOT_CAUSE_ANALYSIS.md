# R2 root cause analysis

## DEF-006 — Job match explanation

Learned ranker disclaimer omitted “not a guarantee”. Fixed copy in `job_ranker_service.DISCLAIMER`.

## DEF-007 — Settings defaults

Shell `APP_ENV=test` pollution + outdated `.env.example` comments. Tests isolate `APP_ENV`; fail-closed defaults retained from R0.

## DEF-008 — Portal allowlist

Live hosts require destination + Playwright flags. LinkedIn blocked when off.

## DEF-009 — Vitest

Outdated UI/copy expectations after dashboard, plans, bulk HR, live interview, and placement report redesigns. Tests updated to match shipped UI; no assertion weakening.

## DEF-010 — Automation / agent

Cascade from free-plan application quota (0) when fixtures did not grant metered plans; Celery schedule already includes discovery/brief tasks. Retest green with existing `grant_metered_plan`.

## DEF-011 — Mock interviews

Same entitlement fixture pattern; `grant_metered_plan(..., mock_interviews=10)` restores sessions. Retest green.

## Playwright sync-in-asyncio

`test_browser_launch_isolation_and_download` failed under full suite when Sync API ran on a thread that still conflicted with the loop detector. Forced dedicated worker thread for the sync body.

## Free-plan usage assertions

Activity/admin tests in the dirty tree already expect applications limit `0` for free plan (commercial paywall).
