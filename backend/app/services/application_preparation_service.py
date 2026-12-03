"""Prepare a candidate-and-job package. Nothing here submits an application."""

from __future__ import annotations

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
from backend.app.services.ai_service import AiTask, ai_available, complete, last_call
from backend.app.services.notification_service import notify
from backend.app.services.staff_service import assert_candidate_assignment

CONSENT = "I approve this application package for this job only. This does not authorize submission."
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
    notify(db, user.id, "application_preparation", "Eligibility assessment is ready", "Review missing information before preparation.", "/app/preparations")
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
    text = _resume_text(profile, job, resume)
    generated = resume_service.save_generated_pdf(
        db, user, filename=f"{job.title[:40]}-customized.pdf", data=resume_service.text_pdf(text.splitlines()),
        name=f"Customized for {job.title}"[:255],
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
        "customized_text": text,
        "comparison": "The original resume file is unchanged. The customized PDF uses only stored profile facts.",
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
    notify(db, user.id, "application_preparation", "Application preparation is ready for review", "Nothing has been submitted.", "/app/preparations")
    return row


def grounded_skills(claimed: list[str], stored: list[str]) -> list[str]:
    allowed = {item.lower() for item in stored}
    return [item for item in claimed if item.lower() in allowed]


def _package(db, profile, job):
    skills = grounded_skills(_skills(profile.skills if profile else []), _skills(profile.skills if profile else []))
    history = profile.work_history if profile else []
    education = profile.education if profile else []
    summary = (profile.summary if profile else "") or ""
    provider, live = "manual", False
    recorded_usage = None
    if profile is not None and ai_available(db, feature="applications"):
        try:
            generated = complete(
                db, AiTask.RESUME_TAILOR, feature="applications",
                system="Use only the supplied candidate facts. Do not add employers, skills, education, or dates.",
                user=f"Facts: skills={skills}; summary={summary[:500]}; job={job.title}",
                max_tokens=400,
            )
            grounded = bool(generated) and all(
                part.lower() in summary.lower() or part.lower() in " ".join(skills).lower() for part in generated.split()
            )
            if grounded:
                summary = generated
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
        "missing": [name for name, value in (("summary", summary), ("skills", skills), ("education", education), ("employment", history)) if not value],
        "grounding": "Statements are limited to stored profile fields. Missing sections stay empty.",
        "provider": provider,
        "ai_live": live,
        "usage": recorded_usage,
        "not_submitted": True,
    }, provider, live


def _resume_text(profile, job, resume) -> str:
    skills = ", ".join(_skills(profile.skills if profile else [])) or "Not stored"
    history = profile.work_history if profile else []
    lines = [
        f"Customized emphasis for {job.title} at {job.company}.",
        "Original resume file is preserved and is not replaced.",
        f"Source resume id: {resume.id if resume else 'none'}.",
        f"Skills on file: {skills}.",
    ]
    if history:
        lines.append("Employment on file: " + "; ".join(str(item)[:120] for item in history[:5]))
    else:
        lines.append("Employment history: not stored.")
    return "\n".join(lines)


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
    return row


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


def candidate_approve(db, user, preparation_id, consent: str, expected_version: int | None = None):
    row = _owner_or_404(_load(db, preparation_id), user)
    _expect_version(row, expected_version)
    if consent != CONSENT:
        raise AppError("CONSENT_REQUIRED", "The exact consent statement is required.", 422)
    if any(item["required"] and not item["answer"] for item in (row.answers or [])):
        raise AppError("VALIDATION_REQUIRED", "Required answers are missing.", 409)
    if row.status == "prepared":
        _transit(db, row, user, "ready_for_candidate_review", "ready_for_review")
    _claim(db, row, ApplicationPreparation.candidate_approval_status, {"ready_for_candidate_review"})
    approval = ApplicationPreparationApproval(
        preparation_id=row.id, version=row.version, role="candidate", actor_user_id=user.id, consent_text=CONSENT,
    )
    db.add(approval)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("OUTDATED_VERSION", "This version already has a candidate approval.", 409) from exc
    _transit(db, row, user, "candidate_approved", "candidate_approved", {"approval_id": str(approval.id), "version": row.version})
    row.candidate_approval_status = "approved"
    notify(db, user.id, "application_preparation", "You approved this preparation", "This does not submit the application.", "/app/preparations")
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


def agent_review(db, agent, preparation_id, *, decision: str, note: str = "", internal_note: str = "", expected_version: int | None = None):
    row = _assigned(db, agent, _load(db, preparation_id))
    _expect_version(row, expected_version)
    private = (internal_note or "").strip()[:500]
    if decision == "changes":
        _transit(db, row, agent, "agent_changes_requested", "agent_changes", {"correction": note[:500], "version": row.version})
        if private:
            _event(db, row, agent, "internal_note", row.status, row.status, {"note": private}, internal=True)
        notify(db, row.user_id, "application_preparation", "Your reviewer requested changes", "Open the preparation to update it.", "/app/preparations")
    elif decision == "approve":
        if _current_approval(db, row, "candidate") is None:
            raise AppError("APPROVAL_REQUIRED", "The candidate approval is not current.", 409)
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
        notify(db, row.user_id, "application_preparation", "Your reviewer approved the package", "The application has not been submitted.", "/app/preparations")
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
    payload["job_company"] = job.company if job is not None else ""
    return payload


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
    generated_id = (row.customized_resume or {}).get("customized_resume_id")
    generated = db.get(Resume, uuid.UUID(generated_id)) if generated_id else None
    owner_prefix = f"/api/staff/application-preparations/{row.id}/documents" if include_internal else "/api/resumes"
    payload["original_resume"] = None if resume is None else {
        "id": resume.id,
        "name": resume.name,
        "filename": resume.filename,
        "preview": _original_preview(resume),
    }
    payload["original_document"] = _document_view(resume, download_prefix=owner_prefix, include_internal=include_internal)
    payload["customized_document"] = _document_view(generated, download_prefix=owner_prefix, include_internal=include_internal)
    if include_internal:
        candidate = db.get(User, row.user_id)
        payload["candidate_email"] = candidate.email if candidate is not None else ""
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
        if item.get("required") and item.get("verification_status") != "candidate_confirmed"
    ]
    payload["submission_authorized"] = False
    return payload


def list_for_candidate(db, user):
    rows = db.scalars(select(ApplicationPreparation).where(ApplicationPreparation.user_id == user.id).order_by(ApplicationPreparation.created_at.desc())).all()
    return [_with_job(db, row, include_internal=False) for row in rows]


def list_for_agent(db, agent):
    from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment
    candidate_ids = list(db.scalars(select(StaffCandidateAssignment.candidate_user_id).where(
        StaffCandidateAssignment.staff_user_id == agent.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    )))
    if not candidate_ids:
        return []
    rows = db.scalars(select(ApplicationPreparation).where(
        ApplicationPreparation.user_id.in_(candidate_ids),
        ApplicationPreparation.status.notin_(("draft",)),
    ).order_by(ApplicationPreparation.updated_at.desc())).all()
    return [_with_job(db, row, include_internal=True) for row in rows]


def list_for_institute(db, institute: Institute):
    rows = db.scalars(select(ApplicationPreparation).where(ApplicationPreparation.institute_id == institute.id)).all()
    return [public_row(row, include_internal=False) for row in rows]


def get_for_candidate(db, user, preparation_id):
    return detail(db, _owner_or_404(_load(db, preparation_id), user), include_internal=False)


def document_for_agent(db, agent, preparation_id, resume_id):
    row = _assigned(db, agent, _load(db, preparation_id))
    allowed = {row.source_resume_id}
    custom = (row.customized_resume or {}).get("customized_resume_id")
    if custom:
        allowed.add(uuid.UUID(str(custom)))
    if resume_id not in allowed:
        raise AppError("NOT_FOUND", "Document not found", 404)
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != row.user_id:
        raise AppError("NOT_FOUND", "Document not found", 404)
    return resume


def get_for_agent(db, agent, preparation_id):
    return detail(db, _assigned(db, agent, _load(db, preparation_id)), include_internal=True)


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
