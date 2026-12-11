"""Independent Quality Control reviews — PASS / PASS_WITH_WARNINGS / FAIL.

Deterministic authorization gates are mandatory and cannot be overridden by semantic AI.
Semantic evaluation is provider-ready (mock fixtures in automated tests; live deferred).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiQualityReview, AiTask
from backend.app.services import ai_workforce_engine as engine


def record_review(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    workflow_id: uuid.UUID | None,
    task_id: uuid.UUID | None,
    decision: str,
    stage: str,
    evidence: dict | None = None,
    warnings: list | None = None,
) -> AiQualityReview:
    if decision not in {"PASS", "PASS_WITH_WARNINGS", "FAIL"}:
        raise AppError("INVALID_QC_DECISION", "Decision must be PASS, PASS_WITH_WARNINGS, or FAIL.", 400)
    review = AiQualityReview(
        candidate_user_id=candidate_user_id,
        workflow_id=workflow_id,
        task_id=task_id,
        decision=decision,
        stage=stage,
        evidence_json=evidence or {},
        warnings=list(warnings or []),
        blocking=decision == "FAIL",
        reviewer="quality_control",
    )
    db.add(review)
    db.flush()
    if task_id:
        task = db.get(AiTask, task_id)
        if task and task.candidate_user_id == candidate_user_id:
            task.quality_review_id = review.id
            db.flush()
    return review


def evaluate_eligibility(db: Session, *, task: AiTask, match_payload: dict) -> AiQualityReview:
    """Deterministic eligibility QC for the vertical workflow."""
    warnings: list[str] = []
    jobs = match_payload.get("ranked_jobs") or []
    if not jobs:
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_eligibility",
            evidence={"reason": "no_ranked_jobs"},
        )
    top = jobs[0] if isinstance(jobs[0], dict) else {}
    score = float(top.get("score") or 0)
    if score < 0.15:
        decision = "FAIL"
    elif score < 0.35:
        decision = "PASS_WITH_WARNINGS"
        warnings.append("Low match score; candidate should review carefully.")
    else:
        decision = "PASS"
    if not top.get("job_id"):
        decision = "FAIL"
        warnings.append("Missing job_id on top match.")
    return record_review(
        db,
        candidate_user_id=task.candidate_user_id,
        workflow_id=task.workflow_id,
        task_id=task.id,
        decision=decision,
        stage="qc_eligibility",
        evidence={"top": top, "score": score},
        warnings=warnings,
    )


def _semantic_document_findings(db: Session, *, task: AiTask, docs: dict) -> dict[str, Any]:
    """Provider-ready semantic QC — uses mock fixtures unless LIVE is authorized (currently refused)."""
    from backend.app.services.ai_workforce_provider import ProviderRequest, complete_structured

    resume = docs.get("resume") or {}
    letter = docs.get("cover_letter") or {}
    match = docs.get("match") or docs.get("job") or {}
    try:
        resp = complete_structured(
            db,
            ProviderRequest(
                task_key="semantic_qc",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Evaluate candidate fact consistency, resume/cover factual integrity, "
                            "job relevance, qualification consistency, communication accuracy, and completeness."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"resume={resume.get('artifact_ref') or resume.get('output_ref')}; "
                            f"cover={letter.get('artifact_ref') or letter.get('output_ref')}; "
                            f"job={match.get('job_id') or match.get('title')}"
                        ),
                    },
                ],
                candidate_user_id=task.candidate_user_id,
                workflow_id=task.workflow_id,
                task_id=task.id,
                response_schema={
                    "required": ["decision", "findings"],
                    "properties": {
                        "decision": {"type": "string"},
                        "findings": {"type": "array"},
                    },
                },
                estimated_cost_usd=0.0,
            ),
        )
        return {
            "provider_mode": resp.mode.value if hasattr(resp.mode, "value") else str(resp.mode),
            "provider": resp.provider,
            "semantic": resp.content,
            "tested_with": "mock_provider_fixture" if resp.provider == "mock" else resp.provider,
        }
    except Exception as exc:  # noqa: BLE001 — semantic QC is advisory when provider unavailable
        return {
            "provider_mode": "unavailable",
            "semantic": None,
            "tested_with": "deterministic_only",
            "error": str(exc)[:200],
        }


def evaluate_documents(db: Session, *, task: AiTask, docs: dict) -> AiQualityReview:
    warnings: list[str] = []
    resume = docs.get("resume") or {}
    resume_ok = bool(resume.get("artifact_ref") or resume.get("output_ref") or resume.get("resume_id"))
    if resume.get("fabricated") or (resume.get("variant") or {}).get("fabricated"):
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_documents",
            evidence={"reason": "fabricated_resume_content"},
        )
    letter = docs.get("cover_letter") or {}
    letter_ok = letter.get("skipped") is True or bool(
        letter.get("artifact_ref") or letter.get("output_ref") or letter.get("document_id")
    )
    if letter.get("fabricated") or (letter.get("variant") or {}).get("fabricated"):
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_documents",
            evidence={"reason": "fabricated_cover_letter"},
        )
    if not resume_ok:
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_documents",
            evidence={"resume_ok": False, "letter_ok": letter_ok},
        )
    if letter.get("skipped"):
        warnings.append("Cover letter skipped as unnecessary.")

    semantic = _semantic_document_findings(db, task=task, docs=docs)
    sem = (semantic.get("semantic") or {}) if isinstance(semantic, dict) else {}
    findings = list(sem.get("findings") or [])
    for finding in findings:
        if isinstance(finding, dict) and finding.get("severity") == "warning":
            warnings.append(str(finding.get("message") or finding.get("code") or "semantic_warning"))
    decision = "PASS_WITH_WARNINGS" if warnings else "PASS"
    if str(sem.get("decision") or "").upper() == "FAIL":
        # Semantic FAIL cannot override deterministic authorization, but can fail document QC.
        decision = "FAIL"
        warnings.append("Semantic quality control failed.")

    return record_review(
        db,
        candidate_user_id=task.candidate_user_id,
        workflow_id=task.workflow_id,
        task_id=task.id,
        decision=decision,
        stage="qc_documents",
        evidence={
            "resume_ok": True,
            "letter_ok": letter_ok,
            "fabricated": False,
            "semantic": semantic,
            "source_refs": {
                "resume": resume.get("artifact_ref") or resume.get("output_ref"),
                "cover_letter": letter.get("artifact_ref") or letter.get("output_ref") or letter.get("document_id"),
            },
        },
        warnings=warnings,
    )


def evaluate_authorization(
    db: Session,
    *,
    task: AiTask,
    consent_granted: bool,
    approval_valid: bool,
    external_flag_enabled: bool,
) -> AiQualityReview:
    """Deterministic authorization QC — AI cannot override these failures."""
    evidence = {
        "consent_granted": consent_granted,
        "approval_valid": approval_valid,
        "external_flag_enabled": external_flag_enabled,
        "deterministic": True,
    }
    if not consent_granted:
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_authorization",
            evidence={**evidence, "reason": "consent_missing"},
        )
    if not approval_valid:
        return record_review(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            task_id=task.id,
            decision="FAIL",
            stage="qc_authorization",
            evidence={**evidence, "reason": "approval_invalid"},
        )
    return record_review(
        db,
        candidate_user_id=task.candidate_user_id,
        workflow_id=task.workflow_id,
        task_id=task.id,
        decision="PASS",
        stage="qc_authorization",
        evidence=evidence,
    )


def apply_qc_to_task(
    db: Session,
    *,
    task: AiTask,
    worker_name: str,
    fencing_token: int,
    review: AiQualityReview,
) -> AiTask:
    output = {
        "decision": review.decision,
        "stage": review.stage,
        "warnings": review.warnings,
        "review_id": str(review.id),
        "blocking": review.blocking,
    }
    if review.decision == "FAIL":
        return engine.fail_task(
            db,
            task,
            worker_name=worker_name,
            fencing_token=fencing_token,
            error_code="QC_FAIL",
            error_summary=f"Quality Control FAIL at {review.stage}.",
            failure_class="quality",
            retry=False,
        )
    return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing_token, output_json=output, output_ref=f"qc:{review.id}")
