"""JD skill extraction via platform AI (AiTask.JD_EXTRACT)."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.services.ai_service import AiTask, ai_available, complete

_SYSTEM = (
    "You extract and classify skills from a job description. "
    "Reply with JSON only — no markdown — using keys: "
    "tech_stack, technical_skills, other_skills, required_skills, nice_to_have. "
    "Each value is an array of short skill strings."
)


def _empty() -> dict[str, list[str]]:
    return {
        "tech_stack": [],
        "technical_skills": [],
        "other_skills": [],
        "required_skills": [],
        "nice_to_have": [],
    }


def _parse_skills(raw: str) -> dict[str, list[str]]:
    text = (raw or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise AppError("AI_ERROR", "Could not parse JD skill extraction.", 502)
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AppError("AI_ERROR", "JD skill extraction was not valid JSON.", 502) from exc
    out = _empty()
    if not isinstance(data, dict):
        return out
    for key in out:
        vals = data.get(key) or []
        if isinstance(vals, list):
            out[key] = [str(v).strip() for v in vals if str(v).strip()][:40]
        elif isinstance(vals, str) and vals.strip():
            out[key] = [p.strip() for p in re.split(r"[,;|]", vals) if p.strip()][:40]
    return out


def extract_skills(db: Session | None, job_description: str, *, feature: str = "applications") -> dict[str, Any]:
    """Extract classified skills from a JD. Uses applications feature, else resume."""
    jd = (job_description or "").strip()
    if len(jd) < 40:
        raise AppError("VALIDATION_ERROR", "Job description is too short to extract skills.", 422)
    feat = feature
    if not ai_available(db, feature=feat):
        feat = "resume" if ai_available(db, feature="resume") else ""
    if not feat:
        raise AppError("AI_DISABLED", "Platform AI is not enabled for applications or resume.", 503)
    raw = complete(
        db,
        AiTask.JD_EXTRACT,
        system=_SYSTEM,
        user=f"JOB DESCRIPTION:\n{jd[:12000]}",
        feature=feat,
        temperature=0.1,
        max_tokens=1200,
    )
    skills = _parse_skills(raw)
    skills["source"] = "platform_ai"
    return skills
