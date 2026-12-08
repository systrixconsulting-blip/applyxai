"""Prepare a candidate-and-job package. Nothing here submits an application."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.errors import AppError
from backend.app.models import (
    ApplicationPreparation,
    ApplicationPreparationApproval,
    ApplicationPreparationEvent,
    ApplicationPreparationVersion,
    AssignmentStatus,
    Institute,
    InstituteAssignment,
    Job,
    Resume,
    SearchConfig,
    User,
    UserProfile,
)
from backend.app.services import resume_service
from backend.app.services.company_names import board_names, employer_or_blank
from backend.app.services.ai_service import AiTask, ai_available, complete, last_call
from backend.app.services.notification_service import notify
from backend.app.services.staff_service import assert_candidate_assignment

CONSENT = "I approve this application package for this job only. This does not authorize submission."
STANDING_PREFIX = "standing-consent:"
# An answer is settled once the candidate typed it, or the candidate already stated it in their own master profile or
# job brief (the agent copies it in with the label "profile_prefilled"). Neither needs a second confirmation.
CONFIRMED_ANSWER_STATUSES = frozenset({"candidate_confirmed", "profile_prefilled"})
TERMINAL = frozenset({"cancelled", "rejected"})
TRANSITIONS = {
    "draft": {"job_selected", "cancelled"},
    "job_selected": {"eligibility_check", "cancelled"},
    "eligibility_check": {"preparation_in_progress", "validation_required", "cancelled"},
    "preparation_in_progress": {"prepared", "validation_required", "cancelled"},
    "prepared": {"validation_required", "ready_for_candidate_review", "cancelled"},
    "validation_required": {"preparation_in_progress", "ready_for_candidate_review", "cancelled"},
    "ready_for_candidate_review": {"candidate_changes_requested", "candidate_approved", "cancelled"},
    "candidate_changes_requested": {"preparation_in_progress", "cancelled"},
    "candidate_approved": {"agent_review_pending", "ready_for_candidate_review", "cancelled"},
    "agent_review_pending": {"agent_changes_requested", "agent_approved", "on_hold", "rejected"},
    "agent_changes_requested": {"preparation_in_progress", "cancelled"},
    "agent_approved": {"on_hold", "candidate_changes_requested"},
    "on_hold": {"agent_review_pending", "cancelled"},
    "rejected": set(),
    "cancelled": set(),
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _skills(values) -> list[str]:
    return [str(item).strip() for item in (values or []) if str(item).strip()]


def _event(db, row, actor, action, before, after, detail=None, internal=False):
    db.add(ApplicationPreparationEvent(
        preparation_id=row.id, actor_user_id=actor.id, action=action,
        from_status=before, to_status=after, detail=detail or {}, internal=internal,
    ))


def _transit(db, row, actor, status, action, detail=None, internal=False):
    if status not in TRANSITIONS.get(row.status, set()):
        raise AppError("INVALID_TRANSITION", f"Cannot move from {row.status} to {status}.", 409)
    before = row.status
    row.status = status
    _event(db, row, actor, action, before, status, detail, internal)
    return row


def _active(db, user_id, job_id):
    return db.scalar(select(ApplicationPreparation).where(
        ApplicationPreparation.user_id == user_id,
        ApplicationPreparation.job_id == job_id,
        ApplicationPreparation.status.notin_(tuple(TERMINAL)),
    ))


def _load(db, preparation_id):
    row = db.get(ApplicationPreparation, preparation_id)
    if row is None:
        raise AppError("NOT_FOUND", "Preparation not found", 404)
    return row


def _owner_or_404(row, user):
    if row.user_id != user.id:
        raise AppError("NOT_FOUND", "Preparation not found", 404)
    return row


def create_draft(db, user: User, job_id: uuid.UUID, idempotency_key: str, *, institute: Institute | None = None) -> ApplicationPreparation:
    existing_key = db.scalar(select(ApplicationPreparation).where(ApplicationPreparation.idempotency_key == idempotency_key))
    if existing_key is not None:
        if existing_key.user_id != user.id:
            raise AppError("NOT_FOUND", "Preparation not found", 404)
        return existing_key
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None or job.verification_status == "needs_review":
        raise AppError("NOT_FOUND", "Job not found", 404)
    active = _active(db, user.id, job.id)
    if active is not None:
        return active
    from backend.app.services import job_verification_service

    job_verification_service.block_if_scam(db, job)  # a scam posting never gets a resume, whoever asks
    row = ApplicationPreparation(
        user_id=user.id, job_id=job.id, idempotency_key=idempotency_key,
        institute_id=institute.id if institute is not None else None, status="draft",
    )
    db.add(row)
    db.flush()
    _event(db, row, user, "created", "", "draft", {"job_id": str(job.id)})
    _transit(db, row, user, "job_selected", "job_selected", {"job_id": str(job.id)})
    return row


def create_for_assigned_student(db, member_user: User, institute: Institute, candidate_id: uuid.UUID, job_id: uuid.UUID, idempotency_key: str):
    assignment = db.scalar(select(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.student_user_id == candidate_id,
        InstituteAssignment.status == AssignmentStatus.ACTIVE,
    ))
    if assignment is None:
        raise AppError("NOT_FOUND", "Candidate not found", 404)
    candidate = db.get(User, candidate_id)
    if candidate is None:
        raise AppError("NOT_FOUND", "Candidate not found", 404)
    row = create_draft(db, candidate, job_id, idempotency_key, institute=institute)
    _event(db, row, member_user, "institute_context", row.status, row.status, {"institute_id": str(institute.id)})
    return row


def assess(db, user: User, preparation_id: uuid.UUID) -> ApplicationPreparation:
    row = _owner_or_404(_load(db, preparation_id), user)
    if row.status == "job_selected":
        _transit(db, row, user, "eligibility_check", "eligibility_started")
    elif row.status not in {"eligibility_check", "validation_required", "candidate_changes_requested"}:
        raise AppError("INVALID_TRANSITION", f"Cannot assess from {row.status}.", 409)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    job = db.get(Job, row.job_id)
    row.assessment = _assessment(profile, search, job)
    row.validation_status = "needs_input" if row.assessment["missing"] else "checked"
    if row.status == "eligibility_check" and row.assessment["missing"]:
        _transit(db, row, user, "validation_required", "eligibility_recorded")
    notify(db, user.id, "application_preparation", "Eligibility assessment is ready", "Review missing information before preparation.", "/app")
    return row


def _item(name, requirement, used, result, missing, explanation, hard, manual=False):
    return {
        "dimension": name, "requirement": requirement, "candidate_information": used, "result": result,
        "missing_information": missing, "explanation": explanation, "hard": hard, "manual_verification": manual,
    }


def _assessment(profile, search, job) -> dict:
    skills = {item.lower() for item in _skills(profile.skills if profile else [])}
    required = _skills(job.required_skills)
    preferred = _skills(job.preferred_skills)
    items = []
    missing = []
    if required:
        matched = [skill for skill in required if skill.lower() in skills]
        if not skills:
            result, missing_info = "unknown", "candidate skills"
            missing.append("candidate skills")
        elif len(matched) == len(required):
            result, missing_info = "meets_requirement", ""
        elif matched:
            result, missing_info = "partial_match", ""
        else:
            result, missing_info = "does_not_meet", ""
        items.append(_item("required_skills", ", ".join(required), ", ".join(sorted(skills)), result, missing_info,
                           "Required skills are compared only with skills stored on the profile.", True))
    else:
        items.append(_item("required_skills", "", "", "not_applicable", "", "The job does not list required skills.", False))
    if preferred:
        matched = [skill for skill in preferred if skill.lower() in skills]
        result = "unknown" if not skills else ("meets_requirement" if len(matched) == len(preferred) else "partial_match" if matched else "does_not_meet")
        items.append(_item("preferred_skills", ", ".join(preferred), ", ".join(sorted(skills)), result, "" if skills else "candidate skills",
                           "Preferred skills are preferences, not a rejection by themselves.", False))
    years = profile.experience_years if profile else None
    if job.experience_min is None and job.experience_max is None:
        items.append(_item("experience", "", "" if years is None else str(years), "not_applicable", "", "No experience range is stated.", False))
    elif years is None:
        missing.append("experience")
        items.append(_item("experience", f"{job.experience_min or ''}-{job.experience_max or ''}", "", "unknown", "experience",
                           "Experience is missing, so this is not treated as a failure.", True, True))
    elif (job.experience_min is not None and years < job.experience_min) or (job.experience_max is not None and years > job.experience_max):
        items.append(_item("experience", f"{job.experience_min or ''}-{job.experience_max or ''}", str(years), "does_not_meet", "",
                           "Stored experience is outside the stated range.", True))
    else:
        items.append(_item("experience", f"{job.experience_min or ''}-{job.experience_max or ''}", str(years), "meets_requirement", "",
                           "Stored experience is inside the stated range.", True))
    if job.education:
        held = " ".join(str(item) for item in ((profile.education if profile else None) or []))
        if not held:
            missing.append("education")
            items.append(_item("education", job.education, "", "unknown", "education", "Education is not stored.", False, True))
        elif job.education.lower() in held.lower():
            items.append(_item("education", job.education, held, "meets_requirement", "", "Education text overlaps.", False))
        else:
            items.append(_item("education", job.education, held, "does_not_meet", "", "Education text does not overlap.", False))
    else:
        items.append(_item("education", "", "", "not_applicable", "", "No education requirement is stated.", False))
    place = ", ".join(part for part in (job.city, job.country, job.location) if part)
    prefs = _skills(profile.preferred_locations if profile else [])
    if job.work_setting == "remote":
        items.append(_item("location", "remote", ", ".join(prefs), "meets_requirement", "", "The job states remote work.", False))
    elif place and prefs:
        overlap = any(pref.lower() in place.lower() or place.lower() in pref.lower() for pref in prefs)
        items.append(_item("location", place, ", ".join(prefs), "meets_requirement" if overlap else "does_not_meet", "",
                           "Location is a preference comparison.", False))
    else:
        if place and not prefs:
            missing.append("location preference")
        items.append(_item("location", place, ", ".join(prefs), "unknown" if place else "not_applicable", "" if not place else "location preference",
                           "Location cannot be compared.", False))
    if search is not None and search.salary_min is not None and job.salary_max is not None:
        result = "does_not_meet" if job.salary_max < search.salary_min else "meets_requirement"
        items.append(_item("salary", str(job.salary_max), str(search.salary_min), result, "", "Salary is a preference comparison.", False))
    else:
        items.append(_item("salary", "" if job.salary_max is None else str(job.salary_max), "", "unknown", "salary expectation" if job.salary_max else "",
                           "Salary is not compared unless both sides are stored.", False))
    items.append(_item("employment_type", job.employment_type, "", "not_applicable" if not job.employment_type else "unknown",
                       "" if not job.employment_type else "employment preference", "Employment preference is not stored as a hard requirement.", False, True))
    items.append(_item("notice_period", "", "", "unknown", "notice period", "Notice period needs the candidate's confirmation.", False, True))
    items.append(_item("work_authorization", "", "", "unknown", "work authorization", "Work authorization needs the candidate's confirmation.", False, True))
    return {
        "items": items,
        "missing": missing,
        "decision_support": "This assessment is not a guarantee of eligibility, selection, or employment.",
    }


def prepare(db, user: User, preparation_id: uuid.UUID) -> ApplicationPreparation:
    row = _owner_or_404(_load(db, preparation_id), user)
    if row.status == "job_selected":
        assess(db, user, row.id)
    if row.status in {"eligibility_check", "validation_required", "candidate_changes_requested", "agent_changes_requested"}:
        _transit(db, row, user, "preparation_in_progress", "preparation_started")
    elif row.status != "preparation_in_progress":
        raise AppError("INVALID_TRANSITION", f"Cannot prepare from {row.status}.", 409)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    job = db.get(Job, row.job_id)
    resume = db.scalar(select(Resume).where(Resume.user_id == user.id, Resume.is_default.is_(True)))
    package, provider, live = _package(db, profile, job)
    answers = _questions(profile)
    text = _resume_text(profile, job, resume, user=user, package=package)
    resume_label, resume_filename = _customized_resume_label(resume, job)
    company = (job.company or "").strip()
    title = (job.title or "").strip()
    target = f"{title} at {company}".strip(" at") if (title or company) else ""
    generated = resume_service.save_generated_pdf(
        db, user, filename=resume_filename, data=resume_service.resume_pdf(text, target=target),
        name=resume_label,
        metadata={
            "generated_by": "preparation",
            "source_resume_id": str(resume.id) if resume else None,
            "preparation_id": str(row.id),
            "version": row.version,
            "provider": provider,
            "ai_live": live,
        },
    )
    row.package = package
    row.answers = answers
    row.source_resume_id = resume.id if resume is not None else None
    row.customized_resume = {
        "source_resume_id": str(resume.id) if resume else None,
        "customized_resume_id": str(generated.id),
        "original_preserved": True,
        "storage_path_exposed": False,
        "customized_text": text[:8000],
        "comparison": (
            "The original resume file is unchanged. The customized PDF is a full copy of that resume content "
            "(or the stored profile when the file cannot be read), labeled for this employer."
        ),
        "provider": provider,
        "ai_live": live,
    }
    existing_version = db.scalar(select(ApplicationPreparationVersion).where(
        ApplicationPreparationVersion.preparation_id == row.id,
        ApplicationPreparationVersion.version == row.version,
    ))
    if existing_version is not None:
        had_approval = row.candidate_approval_status == "approved" or row.agent_approval_status == "approved"
        row.version += 1
        row.candidate_approval_status = "invalidated" if had_approval else "none"
        row.agent_approval_status = "none"
        from backend.app.services.application_execution_service import invalidate_authorizations
        invalidate_authorizations(db, row)
    generated.ai_metadata = {**(generated.ai_metadata or {}), "preparation_id": str(row.id), "version": row.version}
    flag_modified(generated, "ai_metadata")
    version = ApplicationPreparationVersion(
        preparation_id=row.id, version=row.version, package=package, resume_text=text,
        questions=answers, provider=provider, ai_live=live,
    )
    db.add(version)
    missing_required = [item for item in answers if item["required"] and not item["answer"]]
    row.validation_status = "needs_input" if missing_required else "ready"
    target = "validation_required" if missing_required else "prepared"
    _transit(db, row, user, target, "preparation_recorded", {"provider": provider, "ai_live": live})
    if target == "prepared":
        _transit(db, row, user, "ready_for_candidate_review", "ready_for_review")
    notify(db, user.id, "application_preparation", "Application preparation is ready for review", "Nothing has been submitted.", "/app")
    return row


def grounded_skills(claimed: list[str], stored: list[str]) -> list[str]:
    allowed = {item.lower() for item in stored}
    return [item for item in claimed if item.lower() in allowed]


def _job_description_text(job) -> str:
    """Full JD text used to tailor the resume (description + responsibilities + skills)."""
    parts = [
        str(getattr(job, "title", "") or "").strip(),
        str(getattr(job, "company", "") or "").strip(),
        str(getattr(job, "description", "") or "").strip(),
        str(getattr(job, "responsibilities", "") or "").strip(),
    ]
    required = getattr(job, "required_skills", None) or []
    preferred = getattr(job, "preferred_skills", None) or []
    if required:
        parts.append("Required skills: " + ", ".join(str(s) for s in required if s))
    if preferred:
        parts.append("Preferred skills: " + ", ".join(str(s) for s in preferred if s))
    return "\n\n".join(p for p in parts if p)[:12000]


def _skills_matched_to_jd(skills: list[str], jd: str) -> list[str]:
    """Put JD-overlapping skills first without inventing new ones."""
    if not skills:
        return []
    blob = (jd or "").lower()
    if not blob:
        return list(skills)
    hit, rest = [], []
    for skill in skills:
        if skill and skill.lower() in blob:
            hit.append(skill)
        else:
            rest.append(skill)
    return hit + rest


def _package(db, profile, job):
    skills = grounded_skills(_skills(profile.skills if profile else []), _skills(profile.skills if profile else []))
    history = profile.work_history if profile else []
    education = profile.education if profile else []
    summary = (profile.summary if profile else "") or ""
    jd = _job_description_text(job)
    skills = _skills_matched_to_jd(skills, jd)
    provider, live = "manual", False
    recorded_usage = None
    if profile is not None and ai_available(db, feature="applications"):
        try:
            generated = complete(
                db, AiTask.RESUME_TAILOR, feature="applications",
                system=(
                    "Rewrite the candidate summary for this job description using only the supplied facts. "
                    "Do not add employers, skills, education, degrees, or dates that are not in the facts. "
                    "Emphasize overlapping skills from the JD. Keep it under 120 words, plain professional tone."
                ),
                user=(
                    f"Facts: skills={skills}; summary={summary[:800]}; "
                    f"job_title={job.title}; company={job.company};\n"
                    f"job_description:\n{jd[:3500]}"
                ),
                max_tokens=450,
            )
            # Soft ground: most content words must come from facts or the JD — never invent freely.
            grounded = False
            if generated and len(generated.strip()) > 40:
                content_words = [w for w in generated.replace(",", " ").split() if len(w) > 3]
                ok = sum(
                    1 for w in content_words
                    if w.lower() in summary.lower()
                    or w.lower() in " ".join(skills).lower()
                    or w.lower() in jd.lower()
                )
                grounded = bool(content_words) and (ok / max(len(content_words), 1)) >= 0.55
            if grounded:
                summary = generated.strip()
                provider, live = "existing_gateway", True
            else:
                provider, live = "manual", False
        except AppError:
            provider, live = "manual", False
        usage = last_call()
        recorded_usage = None if usage is None else {
            "attempts": usage.attempts,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "cost_usd": usage.cost_usd,
            "cost_recorded": usage.cost_recorded,
            "error_code": usage.error_code,
        }
    return {
        "profile_summary": summary,
        "job_title": job.title,
        "job_company": job.company,
        "relevant_skills": skills,
        "education": education or [],
        "employment_history": history or [],
        "certifications": [],
        "projects": [],
        "achievements": [],
        "jd_tailored": bool(jd),
        "missing": [name for name, value in (("summary", summary), ("skills", skills), ("education", education), ("employment", history)) if not value],
        "grounding": "Statements are limited to stored profile fields and the job description. Missing sections stay empty.",
        "provider": provider,
        "ai_live": live,
        "usage": recorded_usage,
        "not_submitted": True,
    }, provider, live


def _source_resume_base_name(resume) -> str:
    """Display stem of the master resume (prefer stored name over filename)."""
    if resume is None:
        return "Resume"
    raw = (resume.name or "").strip() or (resume.filename or "").strip() or "Resume"
    if "." in raw and raw.rsplit(".", 1)[-1].lower() in {"pdf", "doc", "docx", "txt"}:
        raw = raw.rsplit(".", 1)[0]
    return raw[:120] or "Resume"


def _customized_resume_label(resume, job) -> tuple[str, str]:
    """Keep the original resume name and mark which employer it was updated for."""
    base = _source_resume_base_name(resume)
    company = (getattr(job, "company", None) or "").strip()
    target = company or (getattr(job, "title", None) or "").strip() or "this role"
    label = f"{base} updated for {target}"[:255]
    safe = "".join(ch if ch.isalnum() or ch in " ._-" else "-" for ch in label).strip(" .-") or "resume-updated"
    return label, f"{safe[:100]}.pdf"


def _format_history_item(item) -> str:
    if isinstance(item, dict):
        parts = []
        for key in (
            "title", "role", "position", "company", "employer", "organization", "degree",
            "school", "institution", "field", "dates", "start", "end", "location",
            "description", "summary", "name",
        ):
            value = str(item.get(key) or "").strip()
            if value and value not in parts:
                parts.append(value)
        if not parts:
            parts = [str(value).strip() for value in item.values() if str(value).strip()]
        return " — ".join(parts)
    return str(item).strip()


def _resume_body_from_source(resume: Resume | None) -> str:
    """Prefer the stored full text of the master resume, then extract from the file."""
    if resume is None:
        return ""
    content = resume.structured_content if isinstance(resume.structured_content, dict) else {}
    for key in ("plain_text", "text"):
        plain = str(content.get(key) or "").strip()
        if plain:
            return plain
    try:
        from backend.app.services import resume_text_service

        path = resume_service.absolute_path(resume)
        if path.is_file():
            text = resume_text_service.extract_text(path, resume.file_type or "pdf")
            if text and text.strip():
                return text.strip()
    except Exception:
        pass
    return ""


def _resume_text_from_profile(user: User | None, profile, job, resume) -> str:
    """Full resume assembled from profile fields when the source file text is unavailable."""
    name = ""
    email = ""
    if user is not None:
        name = " ".join(part for part in (user.first_name, user.last_name) if part).strip()
        email = (user.email or "").strip()
    phone = (profile.phone if profile else "") or ""
    headline = (profile.headline if profile else "") or (profile.current_title if profile else "") or ""
    summary = (profile.summary if profile else "") or ""
    skills = _skills(profile.skills if profile else [])
    if resume is not None and resume.master_skills:
        for skill in _skills(resume.master_skills):
            if skill not in skills:
                skills.append(skill)
    history = [line for line in (_format_history_item(item) for item in (profile.work_history if profile else [])) if line]
    education = [line for line in (_format_history_item(item) for item in (profile.education if profile else [])) if line]
    lines = []
    if name:
        lines.append(name)
    contact = " | ".join(part for part in (phone, email) if part)
    if contact:
        lines.append(contact)
    if headline:
        lines.extend(["", headline])
    if summary:
        lines.extend(["", "Summary", summary])
    if skills:
        lines.extend(["", "Skills", ", ".join(skills)])
    if history:
        lines.extend(["", "Experience", *history])
    if education:
        lines.extend(["", "Education", *education])
    if profile and profile.experience_years is not None:
        lines.extend(["", f"Experience years: {profile.experience_years}"])
    if profile and (profile.current_company or profile.current_title):
        lines.append(
            f"Current: {(profile.current_title or '').strip()}"
            + (f" at {profile.current_company}" if profile.current_company else "")
        )
    if not lines:
        lines = [
            _source_resume_base_name(resume),
            f"Role focus: {job.title} at {job.company}".strip(" at"),
            "No resume text or profile details were available to copy.",
        ]
    return "\n".join(lines)


def _resume_text(profile, job, resume, user: User | None = None, package: dict | None = None) -> str:
    """Build a complete customized resume body from the original resume (or full profile), aligned to the JD."""
    label, _ = _customized_resume_label(resume, job)
    company = (job.company or "").strip()
    title = (job.title or "").strip()
    header = [label]
    if title or company:
        header.append(f"Target role: {title}" + (f" at {company}" if company else ""))
    tailored_summary = str((package or {}).get("profile_summary") or "").strip()
    relevant = [str(s).strip() for s in ((package or {}).get("relevant_skills") or []) if str(s).strip()]
    if tailored_summary:
        header.extend(["", "Professional summary", tailored_summary])
    if relevant:
        header.extend(["", "Skills emphasized for this role", ", ".join(relevant[:24])])
    header.append("")
    body = _resume_body_from_source(resume)
    if not body:
        body = _resume_text_from_profile(user, profile, job, resume)
    # Prefer JD-matched skill order when the body has a Skills section we can soft-replace.
    if relevant and body:
        def _replace_skills(match: re.Match[str]) -> str:
            return match.group(1) + ", ".join(relevant[:24])

        body, _n = re.subn(
            r"(?im)^((?:skills|technical skills|core skills)\s*[:\-]?\s*)(.+)$",
            _replace_skills,
            body,
            count=1,
        )
    return "\n".join(header) + body


def _questions(profile) -> list[dict]:
    del profile
    def row(key, text, kind, required, suggested=""):
        return {
            "key": key, "question": text, "answer_type": kind, "required": required,
            "answer": "", "suggested": suggested, "source": "candidate_confirmation" if required else "optional",
            "verification_status": "unanswered", "review_status": "pending",
        }
    return [
        row("notice_period", "What is your notice period?", "text", True),
        row("work_authorization", "Are you authorized to work in the job location?", "yes_no", True),
        row("availability", "What date can you start?", "date", True),
        row("salary", "What salary do you want to state?", "numeric", False),
        row("employment", "Confirm the employment history to include.", "long_text", False),
    ]


def save_answers(db, user, preparation_id, answers: list[dict]):
    row = _owner_or_404(_load(db, preparation_id), user)
    # A candidate who had approved this package and then edits it has approved the edited version too: the edit is theirs.
    # The agent's approval and any execution authorization still belong to the old version and are reset.
    reapprove = row.candidate_approval_status in {"approved", "invalidated"}
    if row.candidate_approval_status == "approved" or row.agent_approval_status == "approved":
        _invalidate(db, row, user, "answers_changed")
    current = {item["key"]: dict(item) for item in (row.answers or [])}
    for incoming in answers:
        key = str(incoming.get("key") or "")
        if key not in current:
            raise AppError("UNKNOWN_QUESTION", "That question is not part of this package.", 422)
        value = str(incoming.get("answer") or "").strip()
        kind = current[key]["answer_type"]
        if kind == "yes_no" and value not in {"", "yes", "no"}:
            raise AppError("INVALID_ANSWER", "Yes/no answers must be yes or no.", 422)
        if kind == "numeric" and value and not value.isdigit():
            raise AppError("INVALID_ANSWER", "Numeric answers must be digits.", 422)
        current[key]["answer"] = value[:2000]
        current[key]["source"] = "candidate"
        current[key]["verification_status"] = "candidate_confirmed" if value else "unanswered"
    row.answers = list(current.values())
    flag_modified(row, "answers")
    required_open = [item for item in row.answers if item["required"] and not item["answer"]]
    row.validation_status = "needs_input" if required_open else "ready"
    _event(db, row, user, "answers_saved", row.status, row.status, {"count": len(answers)})
    if not required_open and row.status == "validation_required":
        _transit(db, row, user, "ready_for_candidate_review", "validation_completed")
    if reapprove and not required_open and row.status not in TERMINAL:
        _approve_after_edit(db, row, user)
    return row


def _approve_after_edit(db, row, user):
    """The candidate's own edit is their approval of the new version, so they are not asked again. The package goes
    back to the agent for review. Nothing is submitted."""
    from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment

    before = row.status
    row.candidate_approval_status = "approved"
    db.add(ApplicationPreparationApproval(
        preparation_id=row.id, version=row.version, role="candidate", actor_user_id=user.id,
        consent_text=f"{STANDING_PREFIX}candidate-edit:v{row.version}",
    ))
    assignment = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == user.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    row.status = "agent_review_pending" if assignment is not None else "candidate_approved"
    if assignment is not None:
        row.staff_user_id = assignment.staff_user_id
        notify(db, assignment.staff_user_id, "application_preparation", "A candidate updated a package",
               "Review the updated answers. Nothing has been submitted.", "/internal/preparations")
    _event(db, row, user, "candidate_edit_approved", before, row.status, {"version": row.version})


def _invalidate(db, row, actor, reason):
    row.version += 1
    row.candidate_approval_status = "invalidated"
    row.agent_approval_status = "none"
    if row.status in {"candidate_approved", "agent_review_pending", "agent_approved"}:
        target = "candidate_changes_requested" if "candidate_changes_requested" in TRANSITIONS.get(row.status, set()) else row.status
        if target != row.status:
            _transit(db, row, actor, target, reason)
        else:
            _event(db, row, actor, reason, row.status, row.status, {"version": row.version})
    else:
        _event(db, row, actor, reason, row.status, row.status, {"version": row.version})
    from backend.app.services.application_execution_service import invalidate_authorizations
    invalidate_authorizations(db, row)


def _claim(db, row, column, statuses):
    db.flush()
    result = db.execute(
        update(ApplicationPreparation)
        .where(
            ApplicationPreparation.id == row.id,
            ApplicationPreparation.version == row.version,
            column != "approved",
            ApplicationPreparation.status.in_(tuple(statuses)),
        )
        .values({column.key: "approved"})
    )
    if result.rowcount != 1:
        raise AppError("OUTDATED_VERSION", "This version is no longer open for approval.", 409)


def _expect_version(row, expected_version):
    if expected_version is not None and int(expected_version) != row.version:
        raise AppError("OUTDATED_VERSION", "This action does not match the current application version.", 409)


def candidate_approve(db, user, preparation_id, consent: str, expected_version: int | None = None, standing: str = ""):
    """`standing` is a reference to the candidate's recorded standing consent (a verified job brief version).
    It replaces the per-package statement and is stored on the approval so the basis stays auditable."""
    row = _owner_or_404(_load(db, preparation_id), user)
    _expect_version(row, expected_version)
    if standing:
        recorded = f"{STANDING_PREFIX}{standing}"
    elif consent != CONSENT:
        raise AppError("CONSENT_REQUIRED", "The exact consent statement is required.", 422)
    else:
        recorded = CONSENT
    if any(item["required"] and not item["answer"] for item in (row.answers or [])):
        raise AppError("VALIDATION_REQUIRED", "Required answers are missing.", 409)
    if row.status == "prepared":
        _transit(db, row, user, "ready_for_candidate_review", "ready_for_review")
    _claim(db, row, ApplicationPreparation.candidate_approval_status, {"ready_for_candidate_review"})
    approval = ApplicationPreparationApproval(
        preparation_id=row.id, version=row.version, role="candidate", actor_user_id=user.id, consent_text=recorded,
    )
    db.add(approval)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("OUTDATED_VERSION", "This version already has a candidate approval.", 409) from exc
    _transit(db, row, user, "candidate_approved", "candidate_approved", {"approval_id": str(approval.id), "version": row.version})
    row.candidate_approval_status = "approved"
    notify(db, user.id, "application_preparation", "You approved this preparation", "This does not submit the application.", "/app")
    return row


def adopt_brief_approval(db, user, row) -> bool:
    """The candidate sent a job brief to their agent: that is their approval for the agent to review packages for matching
    jobs. A package that is complete and waiting for approval is approved on that basis and sent to the agent. Nothing is
    submitted. A candidate who withdrew an approval keeps control: it is not re-applied."""
    from backend.app.services import job_brief_service

    if row.user_id != user.id or row.status != "ready_for_candidate_review":
        return False
    if row.candidate_approval_status in {"approved", "withdrawn"}:
        return False
    if any(item["required"] and not item["answer"] for item in (row.answers or [])):
        return False
    ref = job_brief_service.approval_ref(db, user.id)
    if not ref:
        return False
    try:
        with db.begin_nested():
            candidate_approve(db, user, row.id, "", expected_version=row.version, standing=ref)
            send_to_agent(db, user, row.id)
    except AppError:
        # No assigned agent yet, or the package changed: the candidate can still approve it by hand.
        db.refresh(row)
        return False
    return True


def _unconfirmed(row) -> list[dict]:
    return [
        item for item in (row.answers or [])
        if item.get("required") and item.get("verification_status") not in CONFIRMED_ANSWER_STATUSES
    ]


def ask_candidate(db, agent, preparation_id):
    """Ask the candidate, in their chat, for the required answers that are not confirmed yet. The candidate answers inside
    the chat message and the answers are saved straight into this package."""
    from backend.app.models import SupportMessage
    from backend.app.services import support_service

    row = _assigned(db, agent, _load(db, preparation_id))
    if row.status in TERMINAL:
        raise AppError("INVALID_TRANSITION", f"This package is {row.status}.", 409)
    open_items = _unconfirmed(row)
    if not open_items:
        raise AppError("NOTHING_TO_ASK", "Every required answer is already confirmed.", 409)
    job = db.get(Job, row.job_id)
    label = f"{job.title} at {job.company}" if job is not None and job.company else (job.title if job is not None else "this job")
    thread = support_service.ensure_thread(db, row.user_id)
    for old in db.scalars(select(SupportMessage).where(
        SupportMessage.thread_id == thread.id, SupportMessage.sender == "agent",
    ).order_by(SupportMessage.created_at.desc()).limit(50)):
        request = (old.meta or {}).get("answer_request")
        if request and request.get("preparation_id") == str(row.id) and request.get("status") == "open":
            old.meta = {**old.meta, "answer_request": {**request, "status": "replaced"}}
    questions = [{"key": i["key"], "question": i["question"], "answer_type": i["answer_type"]} for i in open_items]
    body = (
        f"For your application to {label} I need you to confirm {len(questions)} answer"
        f"{'' if len(questions) == 1 else 's'}. Please fill them in below:\n"
        + "\n".join(f"- {q['question']}" for q in questions)
    )
    result = support_service.post_agent_message(
        db, agent, row.user_id, body,
        extra_meta={"answer_request": {
            "preparation_id": str(row.id), "job": label, "questions": questions, "status": "open",
        }},
    )
    _event(db, row, agent, "answers_requested", row.status, row.status, {"keys": [q["key"] for q in questions]})
    return result["message"]


def answer_in_chat(db, user, message_id, answers: list[dict]):
    """The candidate answers an agent's request inside the chat. The answers are saved into the package as confirmed
    candidate answers and the agent is told in the chat."""
    from backend.app.models import SupportMessage
    from backend.app.services import support_service

    thread = support_service.ensure_thread(db, user.id)
    message = db.get(SupportMessage, message_id)
    request = (message.meta or {}).get("answer_request") if message is not None else None
    if message is None or message.thread_id != thread.id or not request:
        raise AppError("NOT_FOUND", "That request was not found.", 404)
    if request.get("status") != "open":
        raise AppError("REQUEST_CLOSED", "This request was already answered or replaced by a newer one.", 409)
    asked = {q["key"]: q for q in request["questions"]}
    given = {str(a.get("key") or ""): str(a.get("answer") or "").strip() for a in answers}
    unknown = [k for k in given if k not in asked]
    if unknown:
        raise AppError("UNKNOWN_QUESTION", "That question was not asked.", 422)
    blank = [asked[k]["question"] for k in asked if not given.get(k)]
    if blank:
        raise AppError("ANSWER_REQUIRED", "Answer every question: " + "; ".join(blank), 422)
    row = _owner_or_404(_load(db, uuid.UUID(request["preparation_id"])), user)
    if row.status in TERMINAL:
        raise AppError("INVALID_TRANSITION", f"This application is {row.status}.", 409)
    row = save_answers(db, user, row.id, [{"key": k, "answer": v} for k, v in given.items()])
    adopt_brief_approval(db, user, row)
    message.meta = {**message.meta, "answer_request": {
        **request, "status": "answered", "answered_at": _now().isoformat(), "answers": given,
    }}
    summary = f"My answers for {request.get('job') or 'this job'}:\n" + "\n".join(
        f"- {asked[k]['question']} {v}" for k, v in given.items()
    )
    support_service.post_user_message(db, user, summary)
    return row


def withdraw_approval(db, user, preparation_id):
    row = _owner_or_404(_load(db, preparation_id), user)
    approval = _current_approval(db, row, "candidate")
    if approval is None or row.status != "candidate_approved":
        raise AppError("INVALID_TRANSITION", "There is no active candidate approval to withdraw.", 409)
    approval.withdrawn_at = _now()
    row.candidate_approval_status = "withdrawn"
    _transit(db, row, user, "ready_for_candidate_review", "approval_withdrawn", {"approval_id": str(approval.id)})
    return row


def _current_approval(db, row, role):
    return db.scalar(select(ApplicationPreparationApproval).where(
        ApplicationPreparationApproval.preparation_id == row.id,
        ApplicationPreparationApproval.role == role,
        ApplicationPreparationApproval.version == row.version,
        ApplicationPreparationApproval.withdrawn_at.is_(None),
    ))


def send_to_agent(db, user, preparation_id):
    row = _owner_or_404(_load(db, preparation_id), user)
    if _current_approval(db, row, "candidate") is None:
        raise AppError("APPROVAL_REQUIRED", "Candidate approval for this version is required.", 409)
    from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment
    assignment = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == user.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    if assignment is None:
        raise AppError("NO_AGENT", "No assigned Internal Agent can review this package.", 409)
    row.staff_user_id = assignment.staff_user_id
    _transit(db, row, user, "agent_review_pending", "sent_to_agent", {"staff_user_id": str(assignment.staff_user_id)})
    notify(db, assignment.staff_user_id, "application_preparation", "A prepared application is ready for review", "Review the package. It has not been submitted.", "/internal/preparations")
    return row


def _assigned(db, agent, row):
    assert_candidate_assignment(db, agent.id, row.user_id)
    if row.staff_user_id not in {None, agent.id}:
        raise AppError("NOT_FOUND", "Preparation not found", 404)
    return row


def _agent_clears_job(db, agent, row) -> None:
    """Approving a package is the agent's call on the job too: a scam or rejected job can never be approved,
    and a doubtful one is recorded as approved by this agent."""
    from backend.app.services import job_verification_service as jv

    job = db.get(Job, row.job_id)
    if job is None:
        return
    jv.block_if_scam(db, job)
    state = jv.view(jv.verify_job(db, job))
    if state["status"] == "doubt":
        jv.decide(db, agent.id, job.id, "approved", "Approved together with the package.")


def agent_review(db, agent, preparation_id, *, decision: str, note: str = "", internal_note: str = "", expected_version: int | None = None):
    row = _assigned(db, agent, _load(db, preparation_id))
    _expect_version(row, expected_version)
    private = (internal_note or "").strip()[:500]
    if decision == "changes":
        _transit(db, row, agent, "agent_changes_requested", "agent_changes", {"correction": note[:500], "version": row.version})
        if private:
            _event(db, row, agent, "internal_note", row.status, row.status, {"note": private}, internal=True)
        notify(db, row.user_id, "application_preparation", "Your reviewer requested changes", "Open the preparation to update it.", "/app")
    elif decision == "approve":
        if _current_approval(db, row, "candidate") is None:
            raise AppError("APPROVAL_REQUIRED", "The candidate approval is not current.", 409)
        _agent_clears_job(db, agent, row)
        _claim(db, row, ApplicationPreparation.agent_approval_status, {"agent_review_pending"})
        approval = ApplicationPreparationApproval(
            preparation_id=row.id, version=row.version, role="agent", actor_user_id=agent.id, consent_text="",
        )
        db.add(approval)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppError("OUTDATED_VERSION", "This version already has an agent approval.", 409) from exc
        _transit(db, row, agent, "agent_approved", "agent_approved", {"approval_id": str(approval.id), "version": row.version})
        row.agent_approval_status = "approved"
        if note or private:
            _event(db, row, agent, "internal_note", row.status, row.status, {"note": (private or note)[:500]}, internal=True)
        notify(db, row.user_id, "application_preparation", "Your reviewer approved the package", "The application has not been submitted.", "/app")
    elif decision == "hold":
        _transit(db, row, agent, "on_hold", "on_hold", {"version": row.version})
        if note or private:
            _event(db, row, agent, "internal_note", row.status, row.status, {"note": (private or note)[:500]}, internal=True)
    elif decision == "reject":
        _transit(db, row, agent, "rejected", "rejected", {"version": row.version})
        if note or private:
            _event(db, row, agent, "internal_note", row.status, row.status, {"note": (private or note)[:500]}, internal=True)
    else:
        raise AppError("INVALID_DECISION", "Decision is not recognized.", 422)
    return row


def request_changes(db, user, preparation_id, note: str):
    row = _owner_or_404(_load(db, preparation_id), user)
    db.flush()
    result = db.execute(
        update(ApplicationPreparation)
        .where(
            ApplicationPreparation.id == row.id,
            ApplicationPreparation.version == row.version,
            ApplicationPreparation.status == "ready_for_candidate_review",
            ApplicationPreparation.candidate_approval_status != "approved",
        )
        .values(status="candidate_changes_requested", candidate_approval_status="none")
    )
    if result.rowcount != 1:
        raise AppError("OUTDATED_VERSION", "This version is no longer open for correction.", 409)
    db.expire(row)
    row = _load(db, preparation_id)
    _event(db, row, user, "candidate_changes", "ready_for_candidate_review", "candidate_changes_requested", {"note": note[:500]})
    return row


def cancel(db, user, preparation_id):
    row = _owner_or_404(_load(db, preparation_id), user)
    _transit(db, row, user, "cancelled", "cancelled")
    return row


def _with_job(db, row, *, include_internal: bool) -> dict:
    payload = public_row(row, include_internal=include_internal)
    job = db.get(Job, row.job_id)
    payload["job_title"] = job.title if job is not None else ""
    payload["job_company"] = employer_or_blank(job.company, board_names(db)) if job is not None else ""
    if include_internal:
        from backend.app.services import jd_capture_service, job_verification_service

        payload["job_description"] = jd_capture_service.view(job)
        payload["job_url"] = job.job_url if job is not None else ""
        payload["job_source"] = job.platform if job is not None else ""
        payload["verification"] = job_verification_service.views_for(db, [job]).get(job.id) if job is not None else None
    return payload


# Where a package stands, decided once on the server so every screen agrees.
WAITING_ON_CANDIDATE = {
    "job_selected", "eligibility_check", "preparation_in_progress", "validation_required", "ready_for_candidate_review",
    "candidate_changes_requested", "candidate_approved",
}
CLOSED_STATUSES = {"on_hold", "rejected", "cancelled"}
RUN_ACTIVE = {
    "awaiting_authorization", "authorized", "queued", "claimed", "browser_starting", "context_created", "preflight",
    "navigating", "executing", "running", "resuming", "human_intervention_required",
}
RUN_DONE = {"submitted", "submission_pending_confirmation"}


def stage_of(
    row: ApplicationPreparation, *, application_status: str | None, run_status: str | None, verification: dict | None,
    run_simulated: bool = False,
) -> str:
    """review | ready | applying | with_candidate | applied | simulated | blocked | closed

    "simulated" is a run that ended on the built-in mock destination: nothing reached an employer, so it is never "applied"."""
    if application_status == "applied":
        return "applied"
    if run_status in RUN_DONE:
        return "simulated" if run_simulated else "applied"
    if row.status in CLOSED_STATUSES:
        return "closed"
    if verification and verification.get("blocked"):
        return "blocked"
    if row.status == "agent_review_pending":
        return "review"
    if row.status == "agent_approved":
        return "applying" if run_status in RUN_ACTIVE else "ready"
    return "with_candidate"


PIPELINE_STAGES = (
    ("searched", "Searched"),
    ("verified", "Verified"),
    ("matched", "Matched"),
    ("resume", "Resume build"),
    ("applied", "Apply"),
)


def _stage_label(key: str, state: str) -> str:
    """Visible step name. The apply step only reads “Applied” after a real submission."""
    if key == "applied":
        if state == "done":
            return "Applied"
        if state == "current":
            return "Applying"
        return "Apply"
    if key == "resume":
        if state == "done":
            return "Resume ready"
        if state == "current":
            return "Building resume"
        return "Resume build"
    return dict(PIPELINE_STAGES).get(key, key.replace("_", " ").title())


def pipeline_view(db, row: ApplicationPreparation, item: dict) -> dict:
    """The five steps every application moves through on its own: searched, verified, matched, resume built, apply.

    A step is done | current | attention | blocked | pending. The agent is only asked to act when a step says so
    (a doubtful job, or a portal login that only they can add). The apply step is not labeled Applied until submitted."""
    from backend.app.models import JobSiteLogin
    from backend.app.services import job_brief_service, job_login_service
    from backend.app.services.pipeline_service import RELEVANT_MIN_SCORE

    job = db.get(Job, row.job_id)
    verification = item.get("verification") or {}
    score = item.get("match_score")
    applied = item.get("stage") == "applied"
    simulated = item.get("stage") == "simulated"
    readiness = item.get("run_readiness") or {}
    run_active = item.get("run_status") in RUN_ACTIVE
    has_resume = bool((row.customized_resume or {}).get("customized_resume_id"))
    source = (job.platform if job is not None else "").replace("-", " ").replace("_", " ")

    credentials = None
    register_url = ""
    if job is not None:
        waiting = job_brief_service.pending_credentials(db, row.user_id, job)
        site_key = job_login_service.ALIASES.get(job.platform, job.platform)
        if waiting is not None:
            credentials = {**waiting, "blocking": True}
            register_url = job.application_url or job.employer_website or job.job_url or ""
        elif site_key in dict(job_login_service._approved_sites(db)) and not db.scalar(select(JobSiteLogin.id).where(
            JobSiteLogin.user_id == row.user_id, JobSiteLogin.site_key.in_({site_key, job.platform}),
        )):
            credentials = {"kind": "site_login", "site": source or site_key, "site_key": site_key, "task_id": None, "blocking": False}
            # The page where the account is created, else the site's home page, else the job itself.
            register_url = job_login_service.SIGNUP_URLS.get(site_key) or job_login_service._home_url(site_key) or job.job_url or ""

    stages = []
    stages.append({"key": "searched", "state": "done", "detail": f"Found on {source}" if source else "Found by the job search"})

    if not verification or verification.get("status") == "unchecked":
        stages.append({"key": "verified", "state": "pending", "detail": "The job and company are checked before anything is prepared."})
    elif verification.get("blocked"):
        stages.append({"key": "verified", "state": "blocked", "detail": verification.get("summary") or "This job was blocked."})
    elif verification.get("needs_approval"):
        stages.append({"key": "verified", "state": "attention", "detail": "Doubtful. Approve or reject the job below to continue."})
    else:
        score_text = f" · trust {verification['score']}/100" if verification.get("score") is not None else ""
        stages.append({"key": "verified", "state": "done", "detail": f"{verification.get('label', 'Checked')}{score_text}"})

    if score is None:
        stages.append({"key": "matched", "state": "pending", "detail": "Not scored against the candidate's brief yet."})
    elif score >= RELEVANT_MIN_SCORE:
        stages.append({"key": "matched", "state": "done", "detail": f"{round(score)}% match with the brief"})
    else:
        stages.append({"key": "matched", "state": "attention", "detail": f"Only {round(score)}% match: probably unrelated to the brief."})

    if has_resume:
        stages.append({"key": "resume", "state": "done", "detail": "Resume tailored to this job"})
    elif row.status == "preparation_in_progress":
        stages.append({"key": "resume", "state": "current", "detail": "Building the tailored resume now."})
    else:
        stages.append({"key": "resume", "state": "pending", "detail": "Built automatically once the job passes the checks."})

    if applied:
        stages.append({"key": "applied", "state": "done", "detail": "Application submitted"})
    elif simulated:
        stages.append({"key": "applied", "state": "attention", "detail": "Simulated run only: nothing was sent to the employer. Apply by hand, then mark it applied."})
    elif run_active:
        stages.append({"key": "applied", "state": "current", "detail": "Submitting now."})
    elif credentials and credentials["blocking"]:
        stages.append({"key": "applied", "state": "attention", "detail": f"Add the candidate's {credentials['site']} login. It applies by itself right after."})
    elif readiness.get("manual_only"):
        stages.append({"key": "applied", "state": "attention", "detail": "This site cannot be automated. Open the portal, apply, then mark it applied."})
    elif row.status == "agent_approved":
        stages.append({"key": "applied", "state": "pending", "detail": "Ready. It applies automatically."})
    else:
        stages.append({"key": "applied", "state": "pending", "detail": "Applies automatically once both approvals are in."})

    for earlier in stages:
        if earlier["state"] != "done":
            if earlier["state"] == "pending":
                earlier["state"] = "current"
            break
    for number, stage in enumerate(stages, 1):
        stage["label"] = _stage_label(stage["key"], stage["state"])
        stage["number"] = number
    apply_url = ""
    if job is not None:
        apply_url = job.application_url or job.job_url or job.employer_website or ""
    return {
        "stages": stages,
        "apply_url": apply_url,
        "register_url": register_url or apply_url,
        "credentials": credentials,
        "manual_only": bool(readiness.get("manual_only")),
        "submitted": bool(applied),
    }


def capture_job_description(db, agent, preparation_id):
    """Read the JD from the job's link (again) and return the refreshed package."""
    from backend.app.services import jd_capture_service

    row = _assigned(db, agent, _load(db, preparation_id))
    job = db.get(Job, row.job_id)
    if job is None:
        raise AppError("NOT_FOUND", "The job for this package no longer exists.", 404)
    jd_capture_service.capture(db, job, force=True)
    return row


def _document_view(resume: Resume | None, *, download_prefix: str, include_internal: bool) -> dict | None:
    if resume is None:
        return None
    text = ""
    if resume.file_type == "pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(resume_service.absolute_path(resume)))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)[:4000]
        except Exception:
            text = ""
    download = f"{download_prefix}/{resume.id}/download" if not include_internal else f"{download_prefix}/{resume.id}"
    return {
        "id": resume.id,
        "name": resume.name,
        "filename": resume.filename,
        "sha256": resume.sha256,
        "text": text,
        "download_path": download,
    }


def _original_preview(resume: Resume | None) -> str:
    if resume is None:
        return "No source resume is stored."
    content = resume.structured_content or {}
    text = content.get("text") if isinstance(content, dict) else None
    if text:
        return str(text)[:4000]
    return f"Original file “{resume.filename}” is preserved. Its storage path is not shown."


def detail(db, row: ApplicationPreparation, *, include_internal: bool) -> dict:
    payload = _with_job(db, row, include_internal=include_internal)
    resume = db.get(Resume, row.source_resume_id) if row.source_resume_id else None
    fallback = False
    if resume is None and include_internal:
        # A package that is not prepared yet has no source resume: show the candidate's master (default) resume.
        resume = db.scalar(select(Resume).where(Resume.user_id == row.user_id, Resume.is_default.is_(True)))
        if resume is None:
            resume = db.scalar(select(Resume).where(Resume.user_id == row.user_id).order_by(Resume.created_at.desc()))
        fallback = resume is not None
    generated_id = (row.customized_resume or {}).get("customized_resume_id")
    generated = db.get(Resume, uuid.UUID(generated_id)) if generated_id else None
    owner_prefix = f"/api/staff/application-preparations/{row.id}/documents" if include_internal else "/api/resumes"
    payload["original_resume"] = None if resume is None else {
        "id": resume.id,
        "name": resume.name,
        "filename": resume.filename,
        "preview": _original_preview(resume),
        "master": bool(resume.is_default),
        "fallback": fallback,
    }
    if include_internal:
        payload["candidate_resumes"] = [{
            "id": item.id,
            "name": item.name,
            "filename": item.filename,
            "is_default": bool(item.is_default),
            "generated": bool((item.ai_metadata or {}).get("generated_by")) if isinstance(item.ai_metadata, dict) else False,
            "created_at": item.created_at,
            "download_path": f"/api/staff/application-preparations/{row.id}/documents/{item.id}",
        } for item in db.scalars(select(Resume).where(Resume.user_id == row.user_id).order_by(
            Resume.is_default.desc(), Resume.created_at.desc()))]
    payload["original_document"] = _document_view(resume, download_prefix=owner_prefix, include_internal=include_internal)
    payload["customized_document"] = _document_view(generated, download_prefix=owner_prefix, include_internal=include_internal)
    if include_internal:
        candidate = db.get(User, row.user_id)
        payload["candidate_email"] = candidate.email if candidate is not None else ""
        from backend.app.services import application_execution_service, job_brief_service

        readiness = application_execution_service.agent_readiness(db, row)
        payload["run_readiness"] = {**readiness, "run_id": str(readiness["run_id"]) if readiness["run_id"] else None}
        # The candidate sent a job brief but this package has no approval yet: the agent can apply the brief to it.
        payload["brief_can_approve"] = (
            row.candidate_approval_status in {"none", "invalidated"}
            and row.status in {
                "job_selected", "eligibility_check", "validation_required", "candidate_changes_requested",
                "ready_for_candidate_review",
            }
            and bool(job_brief_service.approval_ref(db, row.user_id))
        )
    approvals = db.scalars(select(ApplicationPreparationApproval).where(
        ApplicationPreparationApproval.preparation_id == row.id,
    ).order_by(ApplicationPreparationApproval.created_at)).all()
    payload["approvals"] = [{
        "id": item.id,
        "version": item.version,
        "role": item.role,
        "created_at": item.created_at,
        "withdrawn_at": item.withdrawn_at,
        "current": item.version == row.version and item.withdrawn_at is None,
        "invalidated": item.version != row.version,
    } for item in approvals]
    versions = db.scalars(select(ApplicationPreparationVersion).where(
        ApplicationPreparationVersion.preparation_id == row.id,
    ).order_by(ApplicationPreparationVersion.version)).all()
    payload["versions"] = [{
        "version": item.version,
        "provider": item.provider,
        "ai_live": item.ai_live,
        "resume_text": item.resume_text,
        "current": item.version == row.version,
    } for item in versions]
    assessment = payload["assessment"] or {}
    payload["missing_information"] = assessment.get("missing") or []
    payload["manual_verification"] = [
        item.get("dimension") for item in (assessment.get("items") or []) if item.get("manual_verification")
    ]
    payload["unsupported"] = [
        item for item in (payload["answers"] or [])
        if item.get("required") and item.get("verification_status") not in CONFIRMED_ANSWER_STATUSES
    ]
    payload["submission_authorized"] = False
    return payload


def list_for_candidate(db, user):
    rows = db.scalars(select(ApplicationPreparation).where(ApplicationPreparation.user_id == user.id).order_by(ApplicationPreparation.created_at.desc())).all()
    return [_with_job(db, row, include_internal=False) for row in rows]


def list_for_agent(db, agent, *, candidate_id: uuid.UUID | None = None):
    from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment
    candidate_ids = list(db.scalars(select(StaffCandidateAssignment.candidate_user_id).where(
        StaffCandidateAssignment.staff_user_id == agent.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    )))
    if not candidate_ids:
        return []
    if candidate_id is not None:
        if candidate_id not in candidate_ids:
            return []
        candidate_ids = [candidate_id]
    rows = db.scalars(select(ApplicationPreparation).where(
        ApplicationPreparation.user_id.in_(candidate_ids),
        ApplicationPreparation.status.notin_(("draft",)),
    ).order_by(ApplicationPreparation.updated_at.desc())).all()
    people = {u.id: u for u in db.scalars(select(User).where(User.id.in_(candidate_ids)))}
    from backend.app.models import Application, ApplicationExecutionRequest, JobMatch

    ids = [r.id for r in rows] or [uuid.uuid4()]
    job_ids = {r.job_id for r in rows} or {uuid.uuid4()}
    scores = {(m.user_id, m.job_id): m.score for m in db.scalars(select(JobMatch).where(
        JobMatch.user_id.in_(candidate_ids), JobMatch.job_id.in_(job_ids)))}
    applications = {(a.user_id, a.job_id): a.status.value for a in db.scalars(select(Application).where(
        Application.user_id.in_(candidate_ids), Application.job_id.in_(job_ids)))}
    runs: dict = {}
    simulated_runs: dict = {}
    for req in db.scalars(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.preparation_id.in_(ids)).order_by(ApplicationExecutionRequest.created_at)):
        runs[req.preparation_id] = req.status  # the latest request wins
        simulated_runs[req.preparation_id] = bool(req.simulated_confirmation)
    items = []
    for row in rows:
        item = _with_job(db, row, include_internal=True)
        person = people.get(row.user_id)
        item["candidate_email"] = person.email if person else ""
        item["candidate_name"] = " ".join(p for p in (person.first_name, person.last_name) if p) if person else ""
        item["candidate_user_id"] = row.user_id
        item["updated_at"] = row.updated_at
        item["created_at"] = row.created_at
        item["match_score"] = scores.get((row.user_id, row.job_id))
        item["application_status"] = applications.get((row.user_id, row.job_id))
        item["run_status"] = runs.get(row.id)
        item["stage"] = stage_of(
            row, application_status=item["application_status"], run_status=item["run_status"], verification=item.get("verification"),
            run_simulated=simulated_runs.get(row.id, False),
        )
        items.append(item)
    return items


def list_for_institute(db, institute: Institute):
    rows = db.scalars(select(ApplicationPreparation).where(ApplicationPreparation.institute_id == institute.id)).all()
    return [public_row(row, include_internal=False) for row in rows]


def get_for_candidate(db, user, preparation_id):
    return detail(db, _owner_or_404(_load(db, preparation_id), user), include_internal=False)


def document_for_agent(db, agent, preparation_id, resume_id):
    row = _assigned(db, agent, _load(db, preparation_id))
    # An assigned agent can open any resume this candidate has uploaded or had generated, and nobody else's.
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != row.user_id:
        raise AppError("NOT_FOUND", "Document not found", 404)
    return resume


def get_for_agent(db, agent, preparation_id):
    from backend.app.models import Application, ApplicationExecutionRequest, JobMatch

    from backend.app.services import job_verification_service

    row = _assigned(db, agent, _load(db, preparation_id))
    job = db.get(Job, row.job_id)
    if job is not None:
        job_verification_service.views_for(db, [job], ai_new=1)  # the AI looks at the company before the agent decides
    item = detail(db, row, include_internal=True)
    match = db.scalar(select(JobMatch).where(JobMatch.user_id == row.user_id, JobMatch.job_id == row.job_id))
    application = db.scalar(select(Application).where(Application.user_id == row.user_id, Application.job_id == row.job_id))
    run = db.scalar(
        select(ApplicationExecutionRequest).where(ApplicationExecutionRequest.preparation_id == row.id)
        .order_by(ApplicationExecutionRequest.created_at.desc())
    )
    item["match_score"] = match.score if match is not None else None
    item["application_status"] = application.status.value if application is not None else None
    item["run_status"] = run.status if run is not None else None
    item["updated_at"] = row.updated_at
    item["stage"] = stage_of(
        row, application_status=item["application_status"], run_status=item["run_status"], verification=item.get("verification"),
        run_simulated=bool(run is not None and run.simulated_confirmation),
    )
    item["pipeline"] = pipeline_view(db, row, item)
    return item


_PUBLIC_DETAIL_KEYS = {"version", "job_id", "count", "approval_id", "staff_user_id", "correction"}


def events_for(db, user, preparation_id, *, internal: bool):
    row = _load(db, preparation_id)
    if internal:
        _assigned(db, user, row)
    else:
        _owner_or_404(row, user)
    query = select(ApplicationPreparationEvent).where(ApplicationPreparationEvent.preparation_id == row.id)
    if not internal:
        query = query.where(ApplicationPreparationEvent.internal.is_(False))
    events = []
    for event in db.scalars(query.order_by(ApplicationPreparationEvent.created_at)).all():
        raw = dict(event.detail or {})
        detail = raw if internal else {key: value for key, value in raw.items() if key in _PUBLIC_DETAIL_KEYS}
        events.append({
            "id": event.id, "action": event.action, "from_status": event.from_status, "to_status": event.to_status,
            "detail": detail, "created_at": event.created_at, "internal": bool(event.internal) if internal else False,
        })
    return events


def admin_list_recent(db, params):
    from backend.app.core.pagination import page_response, paginate

    stmt = select(ApplicationPreparation).order_by(ApplicationPreparation.updated_at.desc())
    rows, total = paginate(db, stmt, params)
    user_ids = {row.user_id for row in rows}
    job_ids = {row.job_id for row in rows}
    sentinel = uuid.uuid4()
    people = {
        user.id: user
        for user in db.scalars(select(User).where(User.id.in_(user_ids or [sentinel]))).all()
    }
    jobs = {
        job.id: job
        for job in db.scalars(select(Job).where(Job.id.in_(job_ids or [sentinel]))).all()
    }
    boards = board_names(db)
    items = []
    for row in rows:
        person = people.get(row.user_id)
        job = jobs.get(row.job_id)
        name = " ".join(part for part in (person.first_name, person.last_name) if part) if person else ""
        items.append({
            "id": row.id,
            "candidate_user_id": row.user_id,
            "candidate_email": person.email if person else "",
            "candidate_name": name,
            "job_id": row.job_id,
            "job_title": job.title if job else "",
            "job_company": employer_or_blank(job.company, boards) if job else "",
            "status": row.status,
            "updated_at": row.updated_at,
        })
    return page_response(items, total, params)


def admin_overview(db):
    rows = list(db.scalars(select(ApplicationPreparation)).all())
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    events = db.scalars(select(ApplicationPreparationEvent).where(
        ApplicationPreparationEvent.internal.is_(False),
    ).order_by(ApplicationPreparationEvent.created_at.desc()).limit(20)).all()
    recent = []
    for event in events:
        raw = dict(event.detail or {})
        recent.append({
            "id": event.id,
            "preparation_id": event.preparation_id,
            "action": event.action,
            "from_status": event.from_status,
            "to_status": event.to_status,
            "created_at": event.created_at,
            "detail": {key: value for key, value in raw.items() if key in _PUBLIC_DETAIL_KEYS},
        })
    return {
        "counts": counts,
        "total": len(rows),
        "submitted": 0,
        "failures": sum(1 for row in rows if (row.package or {}).get("error")),
        "validation_required": counts.get("validation_required", 0),
        "candidate_review_pending": counts.get("ready_for_candidate_review", 0),
        "agent_review_pending": counts.get("agent_review_pending", 0),
        "manual_preparations": sum(1 for row in rows if (row.package or {}).get("provider") == "manual" or (row.package or {}).get("ai_live") is False and row.package),
        "invalidated_approvals": sum(1 for row in rows if row.candidate_approval_status == "invalidated"),
        "ai_live_results": sum(1 for row in rows if (row.package or {}).get("ai_live")),
        "recent_events": recent,
    }


def public_row(row: ApplicationPreparation, *, include_internal: bool) -> dict:
    package = dict(row.package or {})
    resume = dict(row.customized_resume or {})
    resume.pop("storage_path", None)
    return {
        "id": row.id,
        "candidate_user_id": row.user_id,
        "job_id": row.job_id,
        "institute_id": row.institute_id,
        "staff_user_id": row.staff_user_id,
        "status": row.status,
        "version": row.version,
        "validation_status": row.validation_status,
        "candidate_approval_status": row.candidate_approval_status,
        "agent_approval_status": row.agent_approval_status,
        "assessment": row.assessment or {},
        "package": package,
        "answers": row.answers or [],
        "customized_resume": resume,
        "submitted": False,
        "internal_notes_visible": include_internal,
    }
