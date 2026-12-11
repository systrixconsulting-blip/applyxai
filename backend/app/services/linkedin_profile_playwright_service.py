"""Server-side LinkedIn profile sync via Playwright (replaces desktop Selenium sync)."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.external_actions import assert_destination_submit_allowed
from backend.app.models import User
from backend.app.services import job_login_service, linkedin_profile_sync_service as lp_sync
from backend.app.services import playwright_runtime as runtime
from backend.app.services import profile_photo_service

logger = logging.getLogger("applyxai.linkedin_profile_playwright")

_CHALLENGE = re.compile(r"(captcha|checkpoint|unusual activity|verify|security check|challenge)", re.I)


@dataclass
class ProfileSyncResult:
    outcome: str  # completed | paused | failed
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    missing_sections: list[str] = field(default_factory=list)
    detail: str = ""
    intervention_type: str = ""
    events: list[dict] = field(default_factory=list)


def _try_login(page, username: str, password: str) -> bool:
    if not username or not password:
        return False
    try:
        if page.locator('input[name="session_key"]:visible, input#username:visible').count() == 0:
            return False
        page.fill('input[name="session_key"], input#username', username, timeout=4000)
        page.fill('input[name="session_password"], input#password', password, timeout=4000)
        page.get_by_role("button", name=re.compile(r"Sign in", re.I)).first.click(timeout=4000)
        page.wait_for_timeout(2500)
        return True
    except Exception:  # noqa: BLE001
        return False


def _emit(events: list[dict], kind: str, **fields) -> None:
    events.append({"event": kind, **fields})


def _fill_intro_field(page, *, aria_hint: str, value: str) -> str:
    if not (value or "").strip():
        return "skipped"
    try:
        edit = page.locator(
            f"button[aria-label*='{aria_hint}' i], a[href*='edit/intro'], #top-card-text-edit-button"
        ).first
        if edit.count() == 0:
            return "failed"
        edit.click(timeout=5000)
        page.wait_for_timeout(600)
        inp = page.locator(
            "input[name*='headline' i], textarea[name*='summary' i], "
            "input[id*='headline' i], textarea[id*='about' i], "
            "div.artdeco-modal input[type='text'], div.artdeco-modal textarea"
        ).first
        if inp.count() == 0:
            page.keyboard.press("Escape")
            return "failed"
        current = ""
        try:
            current = (inp.input_value(timeout=1000) if inp.evaluate("el => el.tagName") else "") or ""
        except Exception:  # noqa: BLE001
            current = (inp.inner_text(timeout=1000) or "").strip()
        if current.strip() and not value:
            page.keyboard.press("Escape")
            return "skipped"
        inp.fill(value[:2600], timeout=4000)
        save = page.get_by_role("button", name=re.compile(r"^Save$", re.I)).first
        if save.count():
            save.click(timeout=4000)
            page.wait_for_timeout(800)
            return "updated"
        page.keyboard.press("Escape")
        return "failed"
    except Exception:  # noqa: BLE001
        try:
            page.keyboard.press("Escape")
        except Exception:  # noqa: BLE001
            pass
        return "failed"


def _apply_section(page, section: str, snapshot: dict, sync_settings: dict, *, photo_path: str) -> str:
    if bool(sync_settings.get("dry_run")):
        return "skipped"
    try:
        page.goto(
            "https://www.linkedin.com/in/me/",
            wait_until="domcontentloaded",
            timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS,
        )
        page.wait_for_timeout(1200)
    except Exception:  # noqa: BLE001
        return "failed"

    if section == "headline":
        text = str(snapshot.get("headline") or "")
        if not text:
            return "skipped"
        return _fill_intro_field(page, aria_hint="headline", value=text)
    if section == "about":
        text = str(snapshot.get("about") or "")
        if not text:
            return "skipped"
        return _fill_intro_field(page, aria_hint="about", value=text)
    if section == "location":
        text = str(snapshot.get("location") or "")
        if not text:
            return "skipped"
        return _fill_intro_field(page, aria_hint="location", value=text)
    if section == "industry":
        text = str(snapshot.get("industry") or "")
        if not text:
            return "skipped"
        return _fill_intro_field(page, aria_hint="industry", value=text)
    if section == "skills":
        skills = list(snapshot.get("skills") or [])[:12]
        if not skills:
            return "skipped"
        # Best-effort: open skills add if present
        try:
            add = page.get_by_role("button", name=re.compile(r"Add a skill|Add skill", re.I)).first
            if add.count() == 0:
                return "skipped"
            for skill in skills[:5]:
                add.click(timeout=3000)
                page.wait_for_timeout(400)
                box = page.locator("input[placeholder*='skill' i], input[aria-label*='skill' i]").first
                if box.count() == 0:
                    page.keyboard.press("Escape")
                    return "skipped"
                box.fill(str(skill)[:80], timeout=3000)
                page.keyboard.press("Enter")
                page.wait_for_timeout(400)
                save = page.get_by_role("button", name=re.compile(r"^Save$|Done", re.I)).first
                if save.count():
                    save.click(timeout=3000)
                page.wait_for_timeout(400)
            return "updated"
        except Exception:  # noqa: BLE001
            return "failed"
    if section == "photo":
        if not photo_path or not Path(photo_path).is_file() or not snapshot.get("has_photo"):
            return "skipped"
        try:
            edit = page.locator("button[aria-label*='photo' i], button[aria-label*='profile picture' i]").first
            if edit.count() == 0:
                return "skipped"
            edit.click(timeout=4000)
            page.wait_for_timeout(500)
            file_input = page.locator("input[type='file']").first
            if file_input.count() == 0:
                page.keyboard.press("Escape")
                return "skipped"
            file_input.set_input_files(photo_path)
            page.wait_for_timeout(1500)
            save = page.get_by_role("button", name=re.compile(r"Save|Apply|Done", re.I)).first
            if save.count():
                save.click(timeout=5000)
            return "updated"
        except Exception:  # noqa: BLE001
            return "failed"
    if section in {"experience", "education"}:
        items = list(snapshot.get(section) or [])
        if not items:
            return "skipped"
        # Record as skipped with note — full multi-entry editors are fragile; completeness tracks missing.
        return "skipped"
    return "skipped"


def run_sync(
    db: Session,
    user: User,
    *,
    run_options: dict | None = None,
    correlation_id: str | None = None,
) -> ProfileSyncResult:
    """Execute LinkedIn profile fill on the central Playwright runtime."""
    opts = lp_sync.normalize_start_options(run_options)
    payload = lp_sync.profile_sync_payload(db, user, opts)
    snapshot = payload["snapshot"]
    plan = [p for p in payload["plan"] if p.get("action") == "fill"]
    settings_blob = payload["settings"]
    events: list[dict] = []

    try:
        assert_destination_submit_allowed()
    except AppError as exc:
        return ProfileSyncResult(outcome="failed", detail=exc.message, events=events)

    creds = job_login_service.get_plain_credentials(db, user.id, "linkedin")
    if not creds or not creds.get("password"):
        return ProfileSyncResult(
            outcome="paused",
            intervention_type="identity",
            detail="Add a LinkedIn login in Vault before server profile sync.",
            events=events,
            missing_sections=[p["section"] for p in plan],
        )

    photo = ""
    if user.profile:
        path = profile_photo_service.photo_path(user.profile)
        if path is not None:
            photo = str(path)

    ctx_id = correlation_id or f"li-profile-{user.id.hex[:12]}-{uuid.uuid4().hex[:8]}"
    runtime.launch()
    runtime.open_context(ctx_id)
    updated = skipped = failed = 0
    missing: list[str] = []
    try:
        context = runtime.context_for(ctx_id)
        page = context.new_page()
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded",
                  timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        page.wait_for_timeout(1200)
        body = ""
        try:
            body = page.inner_text("body", timeout=3000)[:6000]
        except Exception:  # noqa: BLE001
            body = ""
        if _CHALLENGE.search(body):
            return ProfileSyncResult(
                outcome="paused", intervention_type="captcha",
                detail="LinkedIn challenged the session.", events=events,
                missing_sections=[p["section"] for p in plan],
            )
        if page.locator('input[type="password"]:visible').count() and "sign in" in body.lower():
            if not _try_login(page, creds.get("username") or "", creds.get("password") or ""):
                return ProfileSyncResult(
                    outcome="paused", intervention_type="identity",
                    detail="LinkedIn login required.", events=events,
                    missing_sections=[p["section"] for p in plan],
                )

        _emit(events, "profile_sync_started", sections=[p["section"] for p in plan])
        for item in plan:
            section = str(item.get("section") or "")
            if not section:
                continue
            _emit(events, "profile_section_started", section=section, action="fill")
            if opts.get("dry_run"):
                _emit(events, "profile_section_skipped", section=section, reason="dry_run")
                skipped += 1
                continue
            outcome = _apply_section(page, section, snapshot, settings_blob, photo_path=photo)


def execute_and_ingest(db: Session, user: User, run, *, run_options: dict | None = None) -> ProfileSyncResult:
    """Run sync and push PROFILE_* events through ingest for an AutomationJob."""
    from backend.app.models.enums import AutomationStatus
    from backend.app.services import ingest_service

    run.status = AutomationStatus.RUNNING
    db.flush()
    result = run_sync(db, user, run_options=run_options or run.run_options, correlation_id=str(run.id))
    if result.events:
        try:
            ingest_service.ingest_events(db, user.id, result.events, run=run)
        except Exception:  # noqa: BLE001
            logger.exception("profile sync ingest failed")
    if result.outcome == "paused":
        run.status = AutomationStatus.PAUSED
        run.current_job = (result.detail or result.intervention_type or "paused")[:500]
    elif result.outcome == "failed" and not any(e.get("event") == "profile_sync_finished" for e in result.events):
        from datetime import datetime, timezone

        run.status = AutomationStatus.FAILED
        run.finished_at = datetime.now(timezone.utc)
        run.current_job = (result.detail or "failed")[:500]
    db.flush()
    return result
            if outcome == "updated":
                _emit(events, "profile_section_updated", section=section, field=section)
                updated += 1
            elif outcome == "skipped":
                _emit(events, "profile_section_skipped", section=section, reason="already_filled_or_unsupported")
                skipped += 1
                if section in {"experience", "education"} and snapshot.get(section):
                    missing.append(section)
            else:
                _emit(events, "profile_section_skipped", section=section, reason="error")
                failed += 1
                missing.append(section)

        _emit(
            events, "profile_manual_required",
            item="connections_endorsements",
            hint="Add connections, skill endorsements, and verifications on LinkedIn manually.",
        )
        missing.append("manual_checklist")
        _emit(events, "profile_sync_finished", updated=updated, skipped=skipped, failed=failed)
        return ProfileSyncResult(
            outcome="completed",
            updated=updated,
            skipped=skipped,
            failed=failed,
            missing_sections=missing,
            detail=f"Updated {updated}, skipped {skipped}, failed {failed}.",
            events=events,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("linkedin profile playwright sync failed")
        return ProfileSyncResult(outcome="failed", detail=str(exc)[:500], events=events, failed=failed + 1)
    finally:
        try:
            runtime.close_context(ctx_id)
        except Exception:  # noqa: BLE001
            pass
