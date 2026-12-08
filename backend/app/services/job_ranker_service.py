"""Learned job ranker (learned-1). Pure-Python logistic weights; falls back to baseline/brief."""

from __future__ import annotations

import json
import math
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import Job, JobMatch, SearchConfig, User, UserProfile
from backend.app.models.job_embedding import CandidateEmbedding, JobEmbedding
from backend.app.services import job_match as baseline_match
from backend.app.services.ranker_dataset import FEATURE_NAMES, feature_vector, features_as_list, collect_labelled_rows

ENGINE_VERSION = "learned-1"
DISCLAIMER = (
    "Learned ranker score blends model fit with profile overlap. "
    "It is not a guarantee of eligibility or selection."
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _model_dir() -> Path:
    path = Path(settings.JOB_RANKER_MODEL_PATH)
    if not path.is_absolute():
        # Resolve relative to repo root (parent of backend/)
        root = Path(__file__).resolve().parents[3]
        path = root / path
    return path


def _artifact_path() -> Path:
    return _model_dir() / "model.json"


def _sigmoid(x: float) -> float:
    if x >= 20:
        return 1.0
    if x <= -20:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na <= 0 or nb <= 0:
        return 0.0
    return max(0.0, min(dot / (na * nb), 1.0))


def default_weights() -> dict:
    """Hand-tuned bootstrap when no trained artifact exists yet."""
    return {
        "version": ENGINE_VERSION,
        "bias": -0.4,
        "weights": {
            "baseline_score": 2.2,
            "skills_overlap": 1.8,
            "exp_compatible": 0.9,
            "loc_compatible": 0.7,
            "edu_compatible": 0.4,
            "has_salary_overlap": 0.5,
            "candidate_years": 0.2,
            "job_exp_min": 0.1,
            "required_skill_count": 0.05,
            "matched_skill_count": 0.4,
            "embedding_cosine": 1.2,
        },
        "metrics": {"source": "bootstrap_defaults"},
        "feature_names": FEATURE_NAMES,
    }


def load_model() -> dict | None:
    path = _artifact_path()
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save_model(artifact: dict) -> Path:
    directory = _model_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = _artifact_path()
    path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    (directory / "metrics.json").write_text(json.dumps(artifact.get("metrics") or {}, indent=2), encoding="utf-8")
    return path


def score_features(feat: dict[str, float], artifact: dict | None = None) -> float:
    model = artifact or load_model() or default_weights()
    weights = model.get("weights") or {}
    bias = float(model.get("bias") or 0.0)
    z = bias
    for name in FEATURE_NAMES:
        z += float(weights.get(name, 0.0)) * float(feat.get(name, 0.0))
    return _sigmoid(z)


def train_logistic(rows: list, *, epochs: int = 80, lr: float = 0.35) -> dict:
    """Mini-batch-free logistic regression on FEATURE_NAMES (numpy optional)."""
    if not rows:
        art = default_weights()
        art["metrics"] = {"source": "empty_bootstrap", "n": 0}
        return art
    weights = {name: 0.0 for name in FEATURE_NAMES}
    bias = 0.0
    for _ in range(epochs):
        for row in rows:
            feat = row.features if hasattr(row, "features") else row["features"]
            label = float(row.label if hasattr(row, "label") else row["label"])
            weight = float(row.weight if hasattr(row, "weight") else row.get("weight", 1.0))
            x = {name: float(feat.get(name, 0.0)) for name in FEATURE_NAMES}
            pred = score_features(x, {"bias": bias, "weights": weights})
            err = (pred - label) * weight
            bias -= lr * err
            for name in FEATURE_NAMES:
                weights[name] -= lr * err * x[name]
    # Holdout-ish accuracy on train for metrics
    correct = 0
    for row in rows:
        feat = row.features if hasattr(row, "features") else row["features"]
        label = int(row.label if hasattr(row, "label") else row["label"])
        pred = 1 if score_features(feat, {"bias": bias, "weights": weights}) >= 0.5 else 0
        correct += int(pred == label)
    return {
        "version": ENGINE_VERSION,
        "bias": bias,
        "weights": weights,
        "feature_names": FEATURE_NAMES,
        "metrics": {
            "source": "trained",
            "n": len(rows),
            "train_accuracy": round(correct / max(len(rows), 1), 4),
            "positives": sum(1 for r in rows if (r.label if hasattr(r, "label") else r["label"]) == 1),
            "negatives": sum(1 for r in rows if (r.label if hasattr(r, "label") else r["label"]) == 0),
        },
    }


def ensure_bootstrap_model(db: Session | None = None) -> dict:
    existing = load_model()
    if existing is not None:
        return existing
    rows = collect_labelled_rows(db) if db is not None else []
    if len(rows) < 8:
        # Synthetic bootstrap so learned-1 always has an artifact
        synth = []
        for i in range(24):
            baseline = (i % 10) / 10.0
            label = 1 if baseline >= 0.55 else 0
            feat = {name: 0.0 for name in FEATURE_NAMES}
            feat["baseline_score"] = baseline
            feat["skills_overlap"] = baseline
            feat["exp_compatible"] = 1.0 if label else 0.0
            feat["loc_compatible"] = 1.0 if label else 0.2
            from backend.app.services.ranker_dataset import RankerRow
            synth.append(RankerRow("0", str(i), label, 0.5, feat, "synthetic"))
        artifact = train_logistic(synth)
        artifact["metrics"]["source"] = "synthetic_bootstrap"
    else:
        artifact = train_logistic(rows)
    save_model(artifact)
    return artifact


def _text_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:64]


def _profile_text(profile: UserProfile | None, search: SearchConfig | None) -> str:
    parts = []
    if profile is not None:
        parts.extend(profile.skills or [])
        if profile.headline:
            parts.append(profile.headline)
        if profile.summary:
            parts.append(profile.summary[:800])
    if search is not None and search.search_terms:
        parts.extend(search.search_terms if isinstance(search.search_terms, list) else [str(search.search_terms)])
    return " ".join(str(p) for p in parts if p)


def _job_text(job: Job) -> str:
    skills = " ".join(job.required_skills or [])
    return f"{job.title or ''} {job.company or ''} {skills} {(job.description or '')[:1200]}"


def embedding_cosine_for(db: Session, user: User, job: Job) -> float:
    """Best-effort cached cosine; returns 0 when embeddings unavailable."""
    try:
        from backend.app.services.ai_service import ai_available, embed
        from backend.app.services.platform_settings_service import get_effective_ai
    except Exception:
        return 0.0
    # Embeddings ride the same provider as resume AI when configured.
    if not ai_available(db, feature="resume"):
        return 0.0
    try:
        cfg = get_effective_ai(db)
        if cfg.provider == "gemini":
            return 0.0
        model_name = (cfg.models or {}).get("embedding") or "text-embedding-3-small"
    except Exception:
        model_name = "text-embedding-3-small"

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    cand_text = _profile_text(profile, search)
    job_text = _job_text(job)
    if not cand_text.strip() or not job_text.strip():
        return 0.0

    cand_hash = _text_hash(cand_text)
    job_hash = _text_hash(job_text)
    cand_row = db.scalar(
        select(CandidateEmbedding).where(CandidateEmbedding.user_id == user.id, CandidateEmbedding.model_name == model_name)
    )
    job_row = db.scalar(
        select(JobEmbedding).where(JobEmbedding.job_id == job.id, JobEmbedding.model_name == model_name)
    )
    try:
        if cand_row is None or cand_row.text_hash != cand_hash or not cand_row.vector:
            vectors = embed(db, [cand_text[:4000]])
            vec = vectors[0] if vectors else []
            if cand_row is None:
                cand_row = CandidateEmbedding(user_id=user.id, model_name=model_name)
                db.add(cand_row)
            cand_row.vector = vec
            cand_row.text_hash = cand_hash
            cand_row.source_text = cand_text[:2000]
            cand_row.embedded_at = _now()
        if job_row is None or job_row.text_hash != job_hash or not job_row.vector:
            vectors = embed(db, [job_text[:4000]])
            vec = vectors[0] if vectors else []
            if job_row is None:
                job_row = JobEmbedding(job_id=job.id, model_name=model_name)
                db.add(job_row)
            job_row.vector = vec
            job_row.text_hash = job_hash
            job_row.embedded_at = _now()
        db.flush()
        return _cosine(list(cand_row.vector or []), list(job_row.vector or []))
    except Exception:
        return 0.0


def explain_learned(
    db: Session,
    user: User,
    job: Job,
    *,
    baseline: dict | None = None,
    brief_score: float | None = None,
) -> dict:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    base = baseline or baseline_match.explain_match(profile, search, job)
    cosine = embedding_cosine_for(db, user, job) if settings.JOB_RANKER_ENABLED else 0.0
    feat = feature_vector(profile, search, job, baseline=base, embedding_cosine=cosine)
    artifact = load_model() or default_weights()
    model_prob = score_features(feat, artifact)
    model_score = int(round(100 * model_prob))
    heuristic = float(brief_score if brief_score is not None else base.get("score") or 0)
    blend = max(0.0, min(float(settings.JOB_RANKER_BLEND), 1.0))
    final = int(round(blend * model_score + (1.0 - blend) * heuristic))
    final = max(0, min(100, final))
    return {
        **base,
        "score": final,
        "model_score": model_score,
        "heuristic_score": int(heuristic),
        "embedding_cosine": round(cosine, 4),
        "features": feat,
        "explanation": (
            f"{DISCLAIMER} Model {model_score}, heuristic {int(heuristic)}, blend {blend:.2f}. "
            + "; ".join(base.get("positive_matches") or base.get("positives") or [])[:400]
            + f". Engine {ENGINE_VERSION}."
        ),
        "engine_version": ENGINE_VERSION,
    }


def apply_learned_to_match_row(row: JobMatch, learned: dict) -> None:
    row.score = learned["score"]
    row.matched_skills = learned.get("matched_skills") or []
    row.missing_skills = learned.get("missing_skills") or []
    row.experience_compatibility = learned.get("experience_compatibility") or "unknown"
    row.location_compatibility = learned.get("location_compatibility") or "unknown"
    row.education_compatibility = learned.get("education_compatibility") or "unknown"
    row.explanation = learned.get("explanation") or DISCLAIMER
    row.engine_version = ENGINE_VERSION
    detail = dict(row.detail or {})
    detail.update({
        "comparable_count": learned.get("comparable_count", 0),
        "dimensions_evaluated": learned.get("dimensions_evaluated", 0),
        "confidence": learned.get("confidence", "compared"),
        "missing_information": learned.get("missing_information", []),
        "positive_matches": learned.get("positive_matches", []),
        "mismatches": learned.get("mismatches", []),
        "model_score": learned.get("model_score"),
        "heuristic_score": learned.get("heuristic_score"),
        "embedding_cosine": learned.get("embedding_cosine"),
        "features": learned.get("features"),
    })
    row.detail = detail
    row.matched_at = _now()


def ranker_enabled() -> bool:
    return bool(settings.JOB_RANKER_ENABLED)
