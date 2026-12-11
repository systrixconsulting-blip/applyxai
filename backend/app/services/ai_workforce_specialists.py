"""MP-S5.13–21 specialist adapters — reuse existing services; distinguish mock external from real app services."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.resume import Resume
from backend.app.models.user import User, UserProfile
from backend.app.services import ai_workforce_memory as memory
from backend.app.services import ai_workforce_router as router
from backend.app.services.ai_workforce_provider import artifact_hash


def profile_analyst_assess(db: Session, *, candidate_user_id: uuid.UUID, config_revision: int | None = None) -> dict[str, Any]:
    """Reuse master_profile_service — never invent qualifications."""
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="profile_analyst", expected_config_revision=config_revision
    )
    user = db.get(User, candidate_user_id)
    if user is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)

    from backend.app.services import master_profile_service

    payload = master_profile_service.master_profile_payload(db, user)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    master = master_profile_service.ensure_master_data(profile) if profile is not None else {}

    skills = list((master.get("skills") or payload.get("skills") or []))
    experience = list((master.get("experience") or payload.get("experience") or []))
    education = list((master.get("education") or payload.get("education") or []))

    missing: list[str] = []
    if not skills:
        missing.append("skills")
    if not experience:
        missing.append("experience")
    if not (user.first_name or user.last_name):
        missing.append("name")
    if profile is None or not (profile.phone or ""):
        missing.append("phone")

    filled = 4 - len(missing)
    completeness = int(max(0, min(100, filled / 4 * 100)))

    # Verified facts only from existing records; recommendations are inferences.
    verified = {
        "email": user.email,
        "name": f"{user.first_name or ''} {user.last_name or ''}".strip(),
        "skills": skills,
        "experience_count": len(experience),
        "education_count": len(education),
        "provenance": "master_profile_service",
    }
    recommendations = {
        "missing_fields": missing,
        "improvement_hints": [f"Add or verify {m}" for m in missing],
        "provenance": "ai_inference_not_verified",
    }
    memory.upsert_memory(
        db,
        candidate_user_id=candidate_user_id,
        memory_key="profile.completeness",
        memory_kind="inference",
        value={"completeness": completeness, "missing": missing},
        provenance="profile_analyst",
    )
    provider_notes: dict[str, Any] | None = None
    try:
        from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

        resp = complete_structured(
            db,
            ProviderRequest(
                task_key="profile_analysis",
                messages=[
                    {"role": "system", "content": "Summarize verified profile facts only; never invent qualifications."},
                    {"role": "user", "content": f"verified={verified}; missing={missing}"},
                ],
                candidate_user_id=candidate_user_id,
                response_schema={"required": ["summary"], "properties": {"summary": {"type": "string"}}},
                estimated_cost_usd=0.0,
            ),
        )
        provider_notes = {"mode": resp.mode.value, "provider": resp.provider, "content": resp.content}
    except Exception:
        provider_notes = None
    return {
        "worker": "profile_analyst",
        "engine": "master_profile_service",
        "live_external": False,
        "completeness": completeness,
        "verified_facts": verified,
        "recommendations": recommendations,
        "provider_ready": provider_notes,
        "output_schema": "profile_assessment_v1",
    }


def job_discovery_run(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    criteria: dict | None = None,
    use_fixtures: bool = True,
    config_revision: int | None = None,
) -> dict[str, Any]:
    """Reuse job discovery when available; fixtures for controlled external-source testing."""
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="job_discovery", expected_config_revision=config_revision
    )
    criteria = criteria or {}
    titles = list(criteria.get("target_titles") or ["Software Engineer"])
    exclusions = list(criteria.get("company_exclusions") or [])

    # Always exercise existing catalogue/match services first. Fixtures only fill the external boundary.
    from backend.app.models.discovery import JobMatch
    from backend.app.models.job import Job

    exclusion_set = {c.lower() for c in exclusions}
    matches = db.scalars(
        select(JobMatch).where(JobMatch.user_id == candidate_user_id).order_by(JobMatch.updated_at.desc()).limit(50)
    ).all()
    jobs: list[dict] = []
    seen: set = set()
    duplicate_filtered = 0
    for m in matches:
        job = db.get(Job, m.job_id)
        if job is None:
            continue
        if job.id in seen:
            duplicate_filtered += 1
            continue
        company = (job.company or "").lower()
        if company in exclusion_set:
            continue
        title_l = (job.title or "").lower()
        if titles and not any(t.lower() in title_l for t in titles):
            # Keep catalogue hits that don't match titles when criteria empty only; soft filter otherwise.
            if titles != ["Software Engineer"]:
                continue
        seen.add(job.id)
        url = job.job_url or job.application_url or ""
        jobs.append(
            {
                "job_id": str(job.id),
                "title": job.title,
                "company": job.company,
                "url": url,
                "portal_key": (job.platform or "catalogue").lower(),
                "source": job.platform or "existing_catalogue",
                "freshness": "catalogue",
                "provenance": "job_match_catalogue",
                "completeness": getattr(job, "completeness", None),
                "score_hint": getattr(m, "score", None),
            }
        )

    if jobs:
        return {
            "worker": "job_discovery",
            "engine": "existing_job_catalogue",
            "live_external": False,
            "jobs": jobs[:25],
            "duplicate_filtered": duplicate_filtered,
            "progress": {"discovered": len(jobs), "normalized": len(jobs)},
            "criteria": {"target_titles": titles, "company_exclusions": exclusions},
        }

    # External network boundary: approved fixtures only (no live scraping).
    if use_fixtures or not settings.ALLOW_LIVE_EXTERNAL_ACTIONS:
        fixture_jobs = []
        for i, title in enumerate(titles):
            company = "Mock ApplyX Employer"
            if company.lower() in exclusion_set:
                continue
            fixture_jobs.append(
                {
                    "job_id": f"mock-job-{i+1}",
                    "title": title,
                    "company": company,
                    "url": f"https://mock.applyxai.test/jobs/{i+1}",
                    "portal_key": "mock.applyxai.test",
                    "freshness": "fixture",
                    "source": "approved_test_fixture",
                    "provenance": "fixture_discovery",
                }
            )
        return {
            "worker": "job_discovery",
            "engine": "fixture_discovery",
            "live_external": False,
            "jobs": fixture_jobs,
            "duplicate_filtered": 0,
            "progress": {"discovered": len(fixture_jobs), "normalized": len(fixture_jobs)},
            "criteria": {"target_titles": titles, "company_exclusions": exclusions},
        }

    raise AppError("DISCOVERY_EMPTY", "No catalogue jobs and live discovery is disabled.", 409)


def job_matching_rank(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    jobs: list[dict],
    profile: dict | None = None,
    config_revision: int | None = None,
) -> dict[str, Any]:
    """Adapter over existing job_match / job_ranker when job UUIDs exist; fixture ranker otherwise."""
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="job_matching", expected_config_revision=config_revision
    )
    user = db.get(User, candidate_user_id)
    if user is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)

    ranked: list[dict] = []
    real_uuid_jobs = []
    fixture_jobs = []
    for j in jobs:
        jid = str(j.get("job_id") or "")
        try:
            uuid.UUID(jid)
            real_uuid_jobs.append(j)
        except ValueError:
            fixture_jobs.append(j)

    if real_uuid_jobs:
        from backend.app.models.job import Job
        from backend.app.models.preferences import SearchConfig
        from backend.app.services import job_match

        profile_row = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
        for j in real_uuid_jobs:
            job = db.get(Job, uuid.UUID(str(j["job_id"])))
            if job is None:
                continue
            try:
                explanation = job_match.explain_match(profile_row, search, job)
            except Exception:
                explanation = {"score": float(j.get("score") or 0.5), "evidence": ["fallback"], "engine": "job_match_fallback"}
            ranked.append(
                {
                    **j,
                    "score": float(explanation.get("score") or explanation.get("match_score") or 0.5),
                    "evidence": explanation.get("evidence") or explanation.get("reasons") or ["job_match"],
                    "skill_gaps": explanation.get("skill_gaps") or [],
                    "engine": "job_match",
                }
            )

    profile = profile or {}
    for j in fixture_jobs:
        score = 0.55
        if "engineer" in (j.get("title") or "").lower():
            score += 0.2
        if profile.get("full_name") or profile.get("name"):
            score += 0.05
        ranked.append(
            {
                **j,
                "score": round(min(score, 0.99), 3),
                "evidence": ["title_overlap", "fixture_ranker"],
                "skill_gaps": [],
                "engine": "fixture_ranker",
                "disclaimer": "Fixture ranking — not a guarantee of eligibility.",
            }
        )

    ranked.sort(key=lambda x: float(x.get("score") or 0), reverse=True)
    provider_explain: dict[str, Any] | None = None
    if ranked:
        try:
            from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

            top = ranked[0]
            resp = complete_structured(
                db,
                ProviderRequest(
                    task_key="job_match_explain",
                    messages=[
                        {"role": "system", "content": "Explain job relevance using verified profile facts only."},
                        {"role": "user", "content": f"top_job={top.get('title')}; score={top.get('score')}; evidence={top.get('evidence')}"},
                    ],
                    candidate_user_id=candidate_user_id,
                    response_schema={"required": ["explanation"], "properties": {"explanation": {"type": "string"}}},
                    estimated_cost_usd=0.0,
                ),
            )
            provider_explain = {"mode": resp.mode.value, "provider": resp.provider, "content": resp.content}
            ranked[0] = {**top, "provider_explanation": resp.content}
        except Exception:
            provider_explain = None
    return {
        "worker": "job_matching",
        "engine": "job_match+fixture_ranker",
        "live_external": False,
        "ranked_jobs": ranked,
        "provider_ready": provider_explain,
        "comparison": {
            "catalogue_ranked": len(real_uuid_jobs),
            "fixture_ranked": len(fixture_jobs),
        },
    }


def resume_specialist_prepare(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    job_context: dict | None = None,
    config_revision: int | None = None,
) -> dict[str, Any]:
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="resume_specialist", expected_config_revision=config_revision
    )
    resumes = list(db.scalars(select(Resume).where(Resume.user_id == candidate_user_id).order_by(Resume.updated_at.desc())).all())
    base = resumes[0] if resumes else None
    job_context = job_context or {}
    # Deterministic variant — never fabricate employment history; persist structured artifact.
    tailor_notes = None
    try:
        from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

        resp = complete_structured(
            db,
            ProviderRequest(
                task_key="resume_tailor",
                messages=[
                    {"role": "system", "content": "Prioritize verified resume skills only; never invent employers."},
                    {
                        "role": "user",
                        "content": f"job={job_context.get('title')}; company={job_context.get('company')}",
                    },
                ],
                candidate_user_id=candidate_user_id,
                response_schema={"required": ["tailoring_notes"], "properties": {"tailoring_notes": {"type": "string"}}},
                estimated_cost_usd=0.0,
            ),
        )
        tailor_notes = resp.content
    except Exception:
        tailor_notes = None
    content = {
        "source_resume_id": str(base.id) if base else None,
        "source_resume_name": (base.name if base else "profile_derived"),
        "job_title": job_context.get("title") or "",
        "company": job_context.get("company") or "",
        "skills_prioritized": list(job_context.get("skills") or (base.master_skills if base else []) or [])[:20],
        "experience_selected": list(((base.structured_content or {}).get("experience") if base else []) or [])[:10],
        "fact_preservation": True,
        "fabricated": False,
        "ats_friendly": True,
        "engine": "resume_service_library",
        "provider_ready": tailor_notes,
    }
    digest = artifact_hash(content)
    variant = Resume(
        user_id=candidate_user_id,
        name=f"Workforce variant · {(job_context.get('title') or 'role')[:80]}",
        filename=f"workforce-resume-{digest[:12]}.json",
        storage_path=f"workforce/resumes/{candidate_user_id}/{digest}.json",
        file_type="json",
        file_size=len(str(content)),
        sha256=digest,
        is_default=False,
        master_skills=list(content["skills_prioritized"]),
        structured_content={"variant": content, "source_resume_id": content["source_resume_id"]},
        ai_metadata={"worker": "resume_specialist", "fabricated": False, "artifact_hash": digest},
    )
    db.add(variant)
    db.flush()
    return {
        "worker": "resume_specialist",
        "engine": "resume_library",
        "live_external": False,
        "variant": content,
        "resume_id": str(variant.id),
        "artifact_hash": digest,
        "requires_candidate_review": True,
        "output_ref": f"resume:variant:{variant.id}",
        "persisted": True,
    }


def cover_letter_specialist_prepare(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    job_context: dict | None = None,
    resume_ref: str = "",
    config_revision: int | None = None,
    workflow_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    from backend.app.models.ai_workforce import AiCoverLetterDocument
    from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="cover_letter_specialist", expected_config_revision=config_revision
    )
    user = db.get(User, candidate_user_id)
    job_context = job_context or {}
    name = f"{(user.first_name if user else '')} {(user.last_name if user else '')}".strip() or "Candidate"
    company = job_context.get("company") or "the hiring team"
    title = job_context.get("title") or "the role"
    job_id_raw = job_context.get("job_id")
    job_uuid = None
    if job_id_raw:
        try:
            job_uuid = uuid.UUID(str(job_id_raw))
        except (ValueError, TypeError):
            job_uuid = None

    # LIVE failures must never silently become template letters.
    # MOCK/TEST may use a factual deterministic template when the fixture omits a body.
    from backend.app.services import ai_workforce_provider as provider_mod

    try:
        mode = provider_mod.resolve_mode()
    except AppError:
        mode = provider_mod.ProviderMode.MOCK

    provider_body = None
    provider_mode = mode.value
    try:
        resp = complete_structured(
            db,
            ProviderRequest(
                task_key="cover_letter_gen",
                messages=[
                    {"role": "system", "content": "Draft a factual cover letter using only verified profile facts."},
                    {
                        "role": "user",
                        "content": f"Candidate: {name}. Role: {title} at {company}. Resume ref: {resume_ref}",
                    },
                ],
                candidate_user_id=candidate_user_id,
                workflow_id=workflow_id,
                response_schema={
                    "required": ["body"],
                    "properties": {"body": {"type": "string"}},
                },
                estimated_cost_usd=0.02 if mode == provider_mod.ProviderMode.LIVE else 0.0,
            ),
        )
        provider_mode = resp.mode.value if hasattr(resp.mode, "value") else str(resp.mode)
        provider_body = (resp.content or {}).get("body")
        if (resp.content or {}).get("fabricated") in (True, "true", "True"):
            raise AppError("FABRICATED_CONTENT", "Cover letter provider marked content as fabricated.", 422)
    except AppError as err:
        live_fail_codes = {
            "BUDGET_EXHAUSTED",
            "CANDIDATE_BUDGET_EXHAUSTED",
            "PROVIDER_AUTH_FAILED",
            "PROVIDER_RATE_LIMITED",
            "PROVIDER_QUOTA_EXHAUSTED",
            "PROVIDER_TIMEOUT",
            "PROVIDER_UNAVAILABLE",
            "PROVIDER_INVALID_RESPONSE",
            "PROVIDER_UNSUPPORTED",
            "AI_DISABLED",
            "INVALID_MODEL",
            "BUDGET_UNSAFE",
            "CONSENT_REQUIRED",
            "WORKFORCE_SUSPENDED",
            "MODE_BLOCKS_LIVE_AI",
            "FABRICATED_CONTENT",
            "LIVE_PROVIDER_UNAVAILABLE",
        }
        if mode == provider_mod.ProviderMode.LIVE or err.code in live_fail_codes:
            raise
        provider_body = None
    except Exception:
        if mode == provider_mod.ProviderMode.LIVE:
            raise
        provider_body = None

    if not provider_body and mode == provider_mod.ProviderMode.LIVE:
        raise AppError("PROVIDER_INVALID_RESPONSE", "LIVE cover letter provider returned an empty body.", 502)

    # Factual template only for MOCK/TEST — no invented achievements.
    body = provider_body or (
        f"Dear {company} hiring team,\n\n"
        f"I am writing to express interest in the {title} position. "
        f"My application materials reflect verified experience already on my ApplyX profile. "
        f"I welcome the opportunity to discuss how my background aligns with your needs.\n\n"
        f"Sincerely,\n{name}\n"
    )
    content = {
        "body": body,
        "job_title": title,
        "company": company,
        "resume_ref": resume_ref,
        "fabricated": False,
        "tone": "professional",
        "provider_mode": provider_mode,
    }
    digest = artifact_hash(content)

    prior = db.scalars(
        select(AiCoverLetterDocument)
        .where(
            AiCoverLetterDocument.candidate_user_id == candidate_user_id,
            AiCoverLetterDocument.job_title == title,
            AiCoverLetterDocument.company == company,
        )
        .order_by(AiCoverLetterDocument.version.desc())
    ).first()
    version = (prior.version + 1) if prior is not None else 1
    if prior is not None and prior.status != "superseded":
        prior.status = "superseded"
        db.flush()

    doc = AiCoverLetterDocument(
        candidate_user_id=candidate_user_id,
        job_id=job_uuid,
        workflow_id=workflow_id,
        title=f"Cover letter — {title} @ {company}",
        company=company,
        job_title=title,
        body=body,
        version=version,
        status="pending_review",
        artifact_hash=digest,
        resume_ref=resume_ref,
        provenance="cover_letter_specialist",
        content_json=content,
        fabricated=False,
    )
    db.add(doc)
    db.flush()

    memory.upsert_memory(
        db,
        candidate_user_id=candidate_user_id,
        memory_key=f"cover_letter.{digest[:12]}",
        memory_kind="preference",
        value={"artifact_hash": digest, "document_id": str(doc.id), "version": version, "persisted": True},
        provenance="cover_letter_specialist",
    )
    return {
        "worker": "cover_letter_specialist",
        "engine": "document_store" if provider_body is None else "provider_ready_mock",
        "live_external": False,
        "variant": content,
        "document_id": str(doc.id),
        "version": version,
        "artifact_hash": digest,
        "requires_candidate_review": True,
        "output_ref": f"cover:document:{doc.id}",
        "artifact_ref": f"cover:document:{doc.id}",
        "persisted": True,
    }


def application_manager_prepare(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    job_context: dict,
    resume_ref: str,
    cover_ref: str,
    config_revision: int | None = None,
) -> dict[str, Any]:
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="application_manager", expected_config_revision=config_revision
    )
    from backend.app.services import ai_workforce_ledger as ledger

    resource = str(job_context.get("job_id") or job_context.get("url") or "unknown-job")
    claim = ledger.claim(
        db,
        candidate_user_id=candidate_user_id,
        action_kind="application_prepare",
        resource_key=resource,
        idempotency_key=f"prep:{resource}:{resume_ref}:{cover_ref}",
        owner_system="WORKFORCE",
        owner_ref="application_manager",
        evidence={"job": job_context},
    )
    package = {
        "job_id": resource,
        "resume_ref": resume_ref,
        "cover_ref": cover_ref,
        "fields_complete": bool(resume_ref),
        "portal_account_ready_required": True,
        "mock_destination": True,
        "live_submission": False,
    }
    ledger.complete(db, claim, fencing_token=claim.fencing_token, evidence={"package": package})
    return {
        "worker": "application_manager",
        "engine": "shared_ledger+prep",
        "live_external": False,
        "package": package,
        "ledger_id": str(claim.id),
        "requires_approval": True,
    }


def mail_manager_process_mock(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    message: dict | None = None,
    config_revision: int | None = None,
) -> dict[str, Any]:
    router.assert_workforce_dispatch(
        db, candidate_user_id=candidate_user_id, worker_key="mail_manager", expected_config_revision=config_revision
    )
    outbound_blocked_reason = ""
    if settings.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED:
        # Still refuse real send — outbound flag alone is insufficient without live auth + evidence.
        outbound_blocked_reason = (
            "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED is on, but mail_manager remains FUNCTIONAL_MOCK "
            "and will not send real email without live authorization."
        )
    else:
        outbound_blocked_reason = "Outbound email is disabled (AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED=false)."
    msg = message or {
        "from": "recruiter@mock.applyxai.test",
        "subject": "Application received",
        "body": "Thank you for applying. We will review your materials.",
    }
    subject = (msg.get("subject") or "").lower()
    body = (msg.get("body") or "").lower()
    # Treat content as untrusted; never extract OTPs for model prompts.
    classification = "recruiter_status"
    if "interview" in subject or "interview" in body:
        classification = "interview_invitation"
    elif "verify" in subject or "otp" in body or "code" in body:
        classification = "verification_challenge"
        # Strip potential secrets from structured output.
        body = "[redacted verification content]"
    provider_mail: dict[str, Any] | None = None
    try:
        from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

        resp = complete_structured(
            db,
            ProviderRequest(
                task_key="mail_classify",
                messages=[
                    {"role": "system", "content": "Classify recruiter mail; never emit secrets or send outbound email."},
                    {"role": "user", "content": f"subject={msg.get('subject')}; body_redacted={body[:200]}"},
                ],
                candidate_user_id=candidate_user_id,
                response_schema={"required": ["classification"], "properties": {"classification": {"type": "string"}}},
                estimated_cost_usd=0.0,
            ),
        )
        provider_mail = {"mode": resp.mode.value, "provider": resp.provider, "content": resp.content}
        if isinstance(resp.content.get("classification"), str) and resp.content["classification"]:
            classification = str(resp.content["classification"])
    except Exception:
        provider_mail = None
    draft = {
        "classification": classification,
        "reply_draft": "Thank you for your message. I look forward to next steps.",
        "requires_candidate_review": True,
        "secrets_exposed": False,
        "outbound_sent": False,
        "outbound_blocked_reason": outbound_blocked_reason,
        "untrusted_input": True,
        "provider_ready": provider_mail,
    }
    return {
        "worker": "mail_manager",
        "engine": "mock_inbox_classifier",
        "live_external": False,
        "inbound": {"from": msg.get("from"), "subject": msg.get("subject"), "body_redacted": body[:500]},
        "result": draft,
    }
