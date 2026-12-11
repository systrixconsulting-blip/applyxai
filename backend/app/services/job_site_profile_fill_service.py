"""Master Profile → job-board account fill (adapter registry + completeness reports)."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.external_actions import assert_destination_submit_allowed
from backend.app.models import User
from backend.app.models.job_site_profile import JobSiteProfileCompletion
from backend.app.services import job_login_service, linkedin_profile_sync_service as lp_sync
from backend.app.services.job_login_service import SIGNUP_URLS

logger = logging.getLogger("applyxai.job_site_profile_fill")

# Completeness percent below which apply is gated for registration-required boards.
DEFAULT_APPLY_GATE_PERCENT = 40

SECTIONS_COMMON = (
    "headline",
    "about",
    "experience",
    "education",
    "skills",
    "location",
    "resume",
    "photo",
)


@dataclass
class FillResult:
    outcome: str  # completed | paused | failed | skipped
    percent: int = 0
    filled_sections: list[str] = field(default_factory=list)
    missing_sections: list[str] = field(default_factory=list)
    detail: str = ""
    intervention_type: str = ""  # otp | captcha | manual | needs_agent | identity


class ProfileFillAdapter(Protocol):
    site_key: str

    def fill(self, db: Session, user: User, plan: dict) -> FillResult: ...


_ADAPTERS: dict[str, ProfileFillAdapter] = {}


def register_adapter(adapter: ProfileFillAdapter) -> None:
    _ADAPTERS[adapter.site_key] = adapter


def build_fill_plan(db: Session, candidate: User, site_key: str) -> dict:
    snapshot = lp_sync.build_snapshot(db, candidate)
    sections: list[dict] = []
    for key in SECTIONS_COMMON:
        preview = ""
        has = False
        if key == "headline":
            preview = snapshot.get("headline") or ""
            has = bool(preview)
        elif key == "about":
            preview = (snapshot.get("about") or "")[:200]
            has = bool(preview)
        elif key == "experience":
            items = snapshot.get("experience") or []
            preview = f"{len(items)} role(s)"
            has = bool(items)
        elif key == "education":
            items = snapshot.get("education") or []
            preview = f"{len(items)} school(s)"
            has = bool(items)
        elif key == "skills":
            skills = snapshot.get("skills") or []
            preview = ", ".join(skills[:6])
            has = len(skills) >= 1
        elif key == "location":
            preview = snapshot.get("location") or ""
            has = bool(preview)
        elif key == "photo":
            has = bool(snapshot.get("has_photo"))
            preview = "Photo on file" if has else ""
        elif key == "resume":
            from backend.app.models import Resume

            resume = db.scalar(select(Resume).where(Resume.user_id == candidate.id).limit(1))
            has = resume is not None
            preview = "Resume on file" if has else ""
        sections.append({
            "section": key,
            "action": "fill" if has else "skip",
            "reason": "" if has else "no_master_data",
            "preview": preview,
        })
    return {
        "site_key": site_key,
        "snapshot": snapshot,
        "sections": sections,
        "adapter": site_key if site_key in _ADAPTERS else "generic",
    }


def _get_or_create_row(db: Session, candidate_id: uuid.UUID, site_key: str) -> JobSiteProfileCompletion:
    row = db.scalar(
        select(JobSiteProfileCompletion).where(
            JobSiteProfileCompletion.candidate_id == candidate_id,
            JobSiteProfileCompletion.site_key == site_key,
        )
    )
    if row is None:
        row = JobSiteProfileCompletion(candidate_id=candidate_id, site_key=site_key)
        db.add(row)
        db.flush()
    return row


def _percent(filled: list[str], missing: list[str], planned: list[str]) -> int:
    total = len(planned) or 1
    done = len([s for s in planned if s in filled])
    # Sections marked missing but automatable still count against completeness.
    return max(0, min(100, int(round(100 * done / total))))


def run_fill(db: Session, candidate_id: uuid.UUID, site_key: str) -> dict:
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    user = db.get(User, candidate_id)
    if user is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)
    plan = build_fill_plan(db, user, key)
    row = _get_or_create_row(db, candidate_id, key)
    row.status = "running"
    row.last_error = ""
    row.intervention_type = ""
    row.last_run_at = datetime.now(timezone.utc)
    db.flush()

    try:
        assert_destination_submit_allowed()
    except AppError as exc:
        row.status = "failed"
        row.last_error = exc.message[:500]
        db.flush()
        return _row_out(row)

    adapter = _ADAPTERS.get(key) or _ADAPTERS.get("generic")
    if adapter is None:
        row.status = "failed"
        row.last_error = "No profile fill adapter registered."
        db.flush()
        return _row_out(row)

    result = adapter.fill(db, user, plan)
    planned = [s["section"] for s in plan["sections"] if s.get("action") == "fill"]
    row.filled_sections = list(result.filled_sections)
    row.missing_sections = list(result.missing_sections)
    row.percent = result.percent or _percent(result.filled_sections, result.missing_sections, planned)
    row.intervention_type = result.intervention_type or ""
    row.last_error = (result.detail or "")[:500]
    row.evidence = {"outcome": result.outcome, "adapter": getattr(adapter, "site_key", key)}
    if result.outcome == "completed":
        row.status = "completed"
    elif result.outcome == "paused":
        row.status = "paused"
    elif result.outcome == "skipped":
        row.status = "completed"
    else:
        row.status = "failed" if result.outcome == "failed" else "needs_agent"
    db.flush()
    return _row_out(row)


def enqueue_fill(
    db: Session,
    candidate_id: uuid.UUID,
    site_key: str,
    *,
    started_by: uuid.UUID | None = None,
) -> dict:
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    row = _get_or_create_row(db, candidate_id, key)
    row.status = "pending"
    row.evidence = {**(row.evidence or {}), "started_by": str(started_by) if started_by else ""}
    db.flush()
    try:
        from backend.app.worker import run_job_site_profile_fill

        run_job_site_profile_fill.delay(str(candidate_id), key)
    except Exception:  # noqa: BLE001
        # Sync fallback when Celery unavailable (tests / local).
        return run_fill(db, candidate_id, key)
    return _row_out(row)


def report_for_candidate(db: Session, candidate_id: uuid.UUID) -> dict:
    rows = list(
        db.scalars(
            select(JobSiteProfileCompletion).where(JobSiteProfileCompletion.candidate_id == candidate_id)
        ).all()
    )
    vault = {r.site_key: r for r in job_login_service._rows(db, candidate_id)}
    items = [_row_out(r) for r in rows]
    # Include vault sites with no completion row yet.
    known = {i["site_key"] for i in items}
    for site_key in vault:
        if site_key not in known:
            items.append({
                "site_key": site_key,
                "status": "pending",
                "percent": 0,
                "missing_sections": [],
                "filled_sections": [],
                "last_run_at": None,
                "last_error": "",
                "intervention_type": "",
                "vaulted": True,
            })
        else:
            for i in items:
                if i["site_key"] == site_key:
                    i["vaulted"] = True
    for i in items:
        i.setdefault("vaulted", i["site_key"] in vault)
    return {"items": items, "apply_gate_percent": _apply_gate_percent()}


def completeness_percent(db: Session, candidate_id: uuid.UUID, site_key: str) -> int | None:
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    row = db.scalar(
        select(JobSiteProfileCompletion).where(
            JobSiteProfileCompletion.candidate_id == candidate_id,
            JobSiteProfileCompletion.site_key == key,
        )
    )
    return None if row is None else int(row.percent or 0)


def _apply_gate_percent() -> int:
    raw = getattr(settings, "JOB_SITE_PROFILE_APPLY_GATE_PERCENT", None)
    try:
        return int(raw) if raw is not None else DEFAULT_APPLY_GATE_PERCENT
    except (TypeError, ValueError):
        return DEFAULT_APPLY_GATE_PERCENT


def apply_gate_blocks(db: Session, candidate_id: uuid.UUID, site_key: str | None) -> str | None:
    """Return a blocking reason if apply should wait for profile fill; else None."""
    if not site_key:
        return None
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    if key not in SIGNUP_URLS:
        return None
    login = job_login_service._rows(db, candidate_id).get(key)
    if login is None:
        return f"Vault login missing for {key}; create the account before applying."
    pct = completeness_percent(db, candidate_id, key)
    gate = _apply_gate_percent()
    if pct is None:
        return f"Profile fill not run yet for {key} (need ≥{gate}%)."
    if pct < gate:
        return f"Profile completeness for {key} is {pct}% (need ≥{gate}%)."
    return None


def _row_out(row: JobSiteProfileCompletion) -> dict:
    return {
        "id": str(row.id),
        "site_key": row.site_key,
        "status": row.status,
        "percent": row.percent,
        "missing_sections": list(row.missing_sections or []),
        "filled_sections": list(row.filled_sections or []),
        "last_run_at": row.last_run_at.isoformat() if row.last_run_at else None,
        "last_error": row.last_error or "",
        "intervention_type": row.intervention_type or "",
        "evidence": row.evidence or {},
    }


# ── Adapters ──────────────────────────────────────────────────────────────────


class _BaseAdapter:
    site_key = "generic"
    profile_url = ""

    def _creds(self, db: Session, user: User) -> dict | None:
        return job_login_service.get_plain_credentials(db, user.id, self.site_key if self.site_key != "generic" else "naukri")

    def _login_page(self, page, username: str, password: str) -> str | None:
        """Return intervention code if blocked, else None."""
        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        if re.search(r"captcha|robot|unusual activity|security check", body, re.I):
            return "captcha"
        if re.search(r"otp|verification code|enter the code", body, re.I):
            return "otp"
        # Best-effort credential fill
        try:
            user_box = page.locator(
                'input[type="email"]:visible, input[name*="user" i]:visible, input[name*="email" i]:visible, '
                'input#username:visible, input[name="session_key"]:visible'
            ).first
            pass_box = page.locator('input[type="password"]:visible').first
            if user_box.count() and pass_box.count() and username and password:
                user_box.fill(username, timeout=3000)
                pass_box.fill(password, timeout=3000)
                btn = page.get_by_role("button", name=re.compile(r"sign in|log in|login|continue", re.I)).first
                if btn.count():
                    btn.click(timeout=3000)
                    page.wait_for_timeout(1500)
        except Exception:  # noqa: BLE001
            pass
        return None

    def _fill_visible_fields(self, page, snapshot: dict) -> tuple[list[str], list[str]]:
        filled: list[str] = []
        missing: list[str] = []
        mapping = [
            ("headline", snapshot.get("headline") or "", r"headline|title|designation|objective"),
            ("about", snapshot.get("about") or "", r"about|summary|bio|objective|description"),
            ("location", snapshot.get("location") or "", r"location|city|current location"),
            ("skills", ", ".join((snapshot.get("skills") or [])[:12]), r"skills|key skills"),
            ("phone", snapshot.get("phone") or "", r"phone|mobile"),
        ]
        for section, value, pattern in mapping:
            if not (value or "").strip():
                continue
            try:
                loc = page.locator(
                    f"textarea[name*='{section}' i], input[name*='{section}' i], "
                    f"textarea[placeholder*='{section}' i], input[placeholder*='{section}' i]"
                ).first
                # Broader aria/label heuristic
                if loc.count() == 0:
                    loc = page.get_by_label(re.compile(pattern, re.I)).first
                if loc.count() == 0:
                    missing.append(section)
                    continue
                current = ""
                try:
                    current = (loc.input_value(timeout=800) or "").strip()
                except Exception:  # noqa: BLE001
                    current = ""
                if current:
                    filled.append(section)  # already present
                    continue
                loc.fill(str(value)[:4000], timeout=3000)
                filled.append(section)
            except Exception:  # noqa: BLE001
                missing.append(section)
        # Experience / education / resume often need dedicated UIs
        if snapshot.get("experience"):
            missing.append("experience")
        if snapshot.get("education"):
            missing.append("education")
        if snapshot.get("has_photo"):
            missing.append("photo")
        return filled, list(dict.fromkeys(missing))

    def fill(self, db: Session, user: User, plan: dict) -> FillResult:
        from backend.app.services import playwright_runtime as runtime

        snapshot = plan.get("snapshot") or {}
        planned = [s["section"] for s in plan.get("sections") or [] if s.get("action") == "fill"]
        key = self.site_key if self.site_key != "generic" else str(plan.get("site_key") or "generic")
        creds = job_login_service.get_plain_credentials(db, user.id, key)
        if not creds or not creds.get("password"):
            return FillResult(
                outcome="paused",
                intervention_type="identity",
                detail=f"Add a {key} login in Vault before profile fill.",
                missing_sections=planned,
            )

        ctx_id = f"fill-{key}-{user.id.hex[:10]}-{uuid.uuid4().hex[:6]}"
        runtime.launch()
        runtime.open_context(ctx_id)
        try:
            context = runtime.context_for(ctx_id)
            page = context.new_page()
            url = self.profile_url or SIGNUP_URLS.get(key) or "https://www.google.com/"
            # Prefer home/login over signup when filling an existing account
            from backend.app.services import job_login_test_service

            login_url = job_login_test_service.login_url_for(key, job_login_service._home_url(key)) or url
            page.goto(login_url, wait_until="domcontentloaded", timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
            page.wait_for_timeout(1000)
            blocked = self._login_page(page, creds.get("username") or "", creds.get("password") or "")
            if blocked:
                return FillResult(
                    outcome="paused",
                    intervention_type=blocked,
                    detail=f"{key} paused: {blocked}",
                    missing_sections=planned,
                )
            # Navigate to a plausible profile/edit URL if adapter defines one
            if self.profile_url and self.profile_url != login_url:
                try:
                    page.goto(self.profile_url, wait_until="domcontentloaded",
                              timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
                    page.wait_for_timeout(800)
                except Exception:  # noqa: BLE001
                    pass
            filled, missing = self._fill_visible_fields(page, snapshot)
            # Try save
            try:
                save = page.get_by_role("button", name=re.compile(r"^Save$|Update|Submit|Continue", re.I)).first
                if save.count() and filled:
                    save.click(timeout=3000)
                    page.wait_for_timeout(800)
            except Exception:  # noqa: BLE001
                pass
            # Anything planned but neither filled nor missing
            for s in planned:
                if s not in filled and s not in missing:
                    missing.append(s)
            pct = _percent(filled, missing, planned)
            return FillResult(
                outcome="completed",
                percent=pct,
                filled_sections=filled,
                missing_sections=missing,
                detail=f"Filled {len(filled)} section(s); {len(missing)} need manual/follow-up.",
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("profile fill failed site=%s", key)
            return FillResult(outcome="failed", detail=str(exc)[:500], missing_sections=planned)
        finally:
            try:
                runtime.close_context(ctx_id)
            except Exception:  # noqa: BLE001
                pass


class LinkedInFillAdapter(_BaseAdapter):
    site_key = "linkedin"
    profile_url = "https://www.linkedin.com/in/me/"

    def fill(self, db: Session, user: User, plan: dict) -> FillResult:
        from backend.app.services import linkedin_profile_playwright_service as li_pw

        result = li_pw.run_sync(db, user, run_options={"include_photo": True})
        planned = [s["section"] for s in plan.get("sections") or [] if s.get("action") == "fill"]
        filled = [s for s in planned if s not in (result.missing_sections or [])]
        # Map sync outcome
        if result.outcome == "paused":
            return FillResult(
                outcome="paused",
                intervention_type=result.intervention_type or "needs_agent",
                detail=result.detail,
                missing_sections=result.missing_sections or planned,
                filled_sections=filled,
                percent=_percent(filled, result.missing_sections or [], planned),
            )
        if result.outcome == "failed":
            return FillResult(
                outcome="failed",
                detail=result.detail,
                missing_sections=result.missing_sections or planned,
            )
        missing = [s for s in (result.missing_sections or []) if s != "manual_checklist"]
        missing.append("manual_checklist")
        filled = [s for s in planned if s not in missing]
        return FillResult(
            outcome="completed",
            percent=_percent(filled, missing, planned),
            filled_sections=filled,
            missing_sections=missing,
            detail=result.detail,
        )


class NaukriFillAdapter(_BaseAdapter):
    site_key = "naukri"
    profile_url = "https://www.naukri.com/mnjuser/profile"

    def _fill_visible_fields(self, page, snapshot: dict) -> tuple[list[str], list[str]]:
        filled, missing = super()._fill_visible_fields(page, snapshot)
        # Naukri-specific: headline / resume headline
        headline = snapshot.get("headline") or ""
        if headline and "headline" not in filled:
            try:
                box = page.locator(
                    "input[placeholder*='resume headline' i], input[name*='resumeHeadline' i], "
                    "#resumeHeadline, textarea[name*='headline' i]"
                ).first
                if box.count():
                    box.fill(headline[:250], timeout=3000)
                    filled.append("headline")
                    if "headline" in missing:
                        missing.remove("headline")
            except Exception:  # noqa: BLE001
                if "headline" not in missing:
                    missing.append("headline")
        # Key skills
        skills = snapshot.get("skills") or []
        if skills and "skills" not in filled:
            try:
                box = page.locator(
                    "input[placeholder*='skill' i], #keySkills, textarea[name*='skill' i]"
                ).first
                if box.count():
                    box.fill(", ".join(skills[:15]), timeout=3000)
                    filled.append("skills")
                    if "skills" in missing:
                        missing.remove("skills")
            except Exception:  # noqa: BLE001
                if "skills" not in missing:
                    missing.append("skills")
        # Resume upload best-effort
        try:
            file_input = page.locator("input[type='file'][accept*='pdf' i], input[type='file']").first
            if file_input.count() == 0:
                if "resume" not in filled:
                    missing.append("resume")
            else:
                missing.append("resume")  # need local path wiring; report gap honestly
        except Exception:  # noqa: BLE001
            missing.append("resume")
        # CTC / notice period if present on master
        return list(dict.fromkeys(filled)), list(dict.fromkeys(missing))


def _make_site_adapter(site_key: str, profile_url: str = "") -> type:
    class _Site(_BaseAdapter):
        pass

    _Site.site_key = site_key
    _Site.profile_url = profile_url
    _Site.__name__ = f"{site_key.replace('-', '_').title()}FillAdapter"
    return _Site


_PROFILE_URLS = {
    "naukri": "https://www.naukri.com/mnjuser/profile",
    "linkedin": "https://www.linkedin.com/in/me/",
    "indeed-india": "https://secure.indeed.com/account",
    "foundit": "https://www.foundit.in/seeker/profile",
    "shine": "https://www.shine.com/myshine/mydashboard/",
    "timesjobs": "https://www.timesjobs.com/candidate/MyTimesJobs.html",
    "internshala": "https://internshala.com/student/profile",
    "unstop": "https://unstop.com/user/profile",
    "instahyre": "https://www.instahyre.com/candidate/profile/",
    "cutshort": "https://cutshort.io/profile",
    "wellfound": "https://wellfound.com/profile/edit",
    "facebook-jobs": "https://www.facebook.com/jobs/",
    "placementindia": "https://www.placementindia.com/job-seekers/",
    "hirist": "https://www.hirist.tech/profile",
    "iimjobs": "https://www.iimjobs.com/profile",
    "freshersworld": "https://www.freshersworld.com/user/profile",
}


def _bootstrap_adapters() -> None:
    register_adapter(LinkedInFillAdapter())
    register_adapter(NaukriFillAdapter())
    for key in SIGNUP_URLS:
        if key in _ADAPTERS:
            continue
        cls = _make_site_adapter(key, _PROFILE_URLS.get(key, ""))
        register_adapter(cls())
    # Explicit generic fallback
    if "generic" not in _ADAPTERS:
        register_adapter(_BaseAdapter())


_bootstrap_adapters()
