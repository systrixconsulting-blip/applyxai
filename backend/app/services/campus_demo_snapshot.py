"""Versioned campus dummy-data snapshot: export from a template institute, import on Load.

The committed file lives at ``backend/app/data/campus_demo_snapshot.json``.
Institutes never see the source account — only “dummy / sample data” in the UI.
"""

from __future__ import annotations

import json
import re
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.errors import AppError
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteAssessmentQuestion,
    InstituteBatch,
    InstituteBlogPost,
    InstituteCertificateTemplate,
    InstituteCourse,
    InstituteEvent,
    InstituteFeePlan,
    InstituteLegalPage,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteReferralCode,
    InstituteRole,
    InstituteTrainer,
)
from backend.app.models.institute import Institute

SNAPSHOT_VERSION = 2
SNAPSHOT_PATH = Path(__file__).resolve().parent.parent / "data" / "campus_demo_snapshot.json"

# Identity / infra keys never overwritten from the snapshot.
PRESERVE_SETTING_KEYS = {
    "custom_domain",
    "custom_subdomain",
    "smtp_enabled",
    "smtp_host",
    "smtp_port",
    "smtp_username",
    "smtp_from_address",
    "smtp_password",
    "smtp_password_encrypted",
    "smtp_password_configured",
    "white_label_enabled",
    "brand_name",
    "logo_url",
    "favicon_url",
    "hide_platform_name",
    "support_email",
    "frontend_theme",
    "frontend_accent",
    "demo_data_loaded_at",
    "demo_data_version",
}

# Settings keys stripped from exports (secrets / host binding).
STRIP_SETTING_KEYS = {
    "custom_domain",
    "custom_subdomain",
    "smtp_enabled",
    "smtp_host",
    "smtp_port",
    "smtp_username",
    "smtp_from_address",
    "smtp_password",
    "smtp_password_encrypted",
    "smtp_password_configured",
    "logo_url",
    "favicon_url",
    "demo_data_loaded_at",
    "demo_data_version",
}

# Table export order (parents before children). Values are column names that map to prior ids.
EXPORT_TABLES: list[tuple[str, type, set[str], dict[str, str]]] = [
    # name, model, extra skip cols, fk field -> table name in id maps
    ("locations", InstituteLocation, set(), {}),
    ("trainers", InstituteTrainer, {"user_id"}, {"location_id": "locations"}),
    ("courses", InstituteCourse, set(), {"location_id": "locations", "trainer_id": "trainers"}),
    ("batches", InstituteBatch, set(), {"course_id": "courses", "location_id": "locations"}),
    ("media", InstituteMediaAsset, {"uploaded_by_user_id"}, {}),
    ("blog_posts", InstituteBlogPost, set(), {}),
    ("legal_pages", InstituteLegalPage, set(), {}),
    ("events", InstituteEvent, set(), {"location_id": "locations"}),
    ("roles", InstituteRole, set(), {}),
    ("referral_codes", InstituteReferralCode, set(), {}),
    ("certificate_templates", InstituteCertificateTemplate, set(), {}),
    ("fee_plans", InstituteFeePlan, set(), {"course_id": "courses"}),
    (
        "assessments",
        InstituteAssessment,
        set(),
        {
            "course_id": "courses",
            "batch_id": "batches",
            "trainer_id": "trainers",
            "location_id": "locations",
        },
    ),
    ("assessment_questions", InstituteAssessmentQuestion, set(), {"assessment_id": "assessments"}),
    (
        "live_classes",
        InstituteLiveClass,
        {"zoom_meeting_id"},
        {"course_id": "courses", "batch_id": "batches", "trainer_id": "trainers"},
    ),
]

SKIP_ALWAYS = {"id", "institute_id", "created_at", "updated_at"}


def default_snapshot_path() -> Path:
    return SNAPSHOT_PATH


def load_snapshot_file(path: Path | None = None) -> dict[str, Any]:
    target = path or SNAPSHOT_PATH
    if not target.is_file():
        raise AppError(
            "DEMO_SNAPSHOT_MISSING",
            "Dummy data package is not installed. Ask an administrator to publish the campus demo snapshot.",
            503,
        )
    raw = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or int(raw.get("version") or 0) < 1:
        raise AppError("DEMO_SNAPSHOT_INVALID", "Dummy data package is invalid.", 500)
    return raw


def export_institute_snapshot(db: Session, institute: Institute) -> dict[str, Any]:
    """Serialize one institute's public campus content into a portable snapshot dict."""
    settings = deepcopy(dict(institute.settings or {}))
    for key in STRIP_SETTING_KEYS:
        settings.pop(key, None)

    tables: dict[str, list[dict[str, Any]]] = {}
    id_maps: dict[str, dict[str, str]] = {}

    for table_name, model, extra_skip, _fks in EXPORT_TABLES:
        rows = list(
            db.scalars(
                select(model).where(model.institute_id == institute.id).order_by(model.created_at.asc())
            ).all()
        )
        serialized: list[dict[str, Any]] = []
        mapping: dict[str, str] = {}
        for idx, row in enumerate(rows):
            stub_id = f"{table_name}:{idx}"
            mapping[str(row.id)] = stub_id
            payload = _row_to_dict(row, SKIP_ALWAYS | extra_skip)
            payload["_id"] = stub_id
            # Keep original UUID strings for FK rewrite in a second pass
            payload["_src_id"] = str(row.id)
            serialized.append(payload)
        id_maps[table_name] = mapping
        tables[table_name] = serialized

    # Rewrite FK columns from source UUIDs to stub ids
    for table_name, _model, _extra, fks in EXPORT_TABLES:
        for payload in tables[table_name]:
            for field, ref_table in fks.items():
                raw = payload.get(field)
                if raw is None or raw == "":
                    continue
                mapped = id_maps.get(ref_table, {}).get(str(raw))
                payload[field] = mapped
            payload.pop("_src_id", None)

    # Remap gallery item ids in settings to media stubs
    gallery = settings.get("site_gallery_item_ids")
    if isinstance(gallery, list) and id_maps.get("media"):
        remapped = []
        for item in gallery:
            hit = id_maps["media"].get(str(item))
            if hit:
                remapped.append(hit)
        settings["site_gallery_item_ids"] = remapped

    brand_tokens = _brand_tokens(institute)
    return {
        "version": SNAPSHOT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "brand_tokens": brand_tokens,
        "settings": settings,
        "tables": tables,
    }


def write_snapshot_file(snapshot: dict[str, Any], path: Path | None = None) -> Path:
    target = path or SNAPSHOT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def apply_snapshot(
    db: Session,
    institute: Institute,
    snapshot: dict[str, Any] | None = None,
    *,
    path: Path | None = None,
    replace_catalogue: bool = False,
) -> dict[str, Any]:
    """Import snapshot into institute. Caller enforces one-shot / upgrade rules."""
    data = snapshot if snapshot is not None else load_snapshot_file(path)
    name = (institute.name or "").strip() or "Campus"
    brand = str((institute.settings or {}).get("brand_name") or "").strip() or name
    tokens = list(data.get("brand_tokens") or [])
    # Always rewrite common leftover dummy brands from template campuses.
    for extra in ("ABC Coaching", "ABC", "telistat", "Telistat", "Inntt", "INNTT", "{{brand_name}}", "{{institute_name}}"):
        if extra not in tokens:
            tokens.append(extra)
    now = datetime.now(timezone.utc)

    if replace_catalogue:
        _clear_snapshot_tables(db, institute.id)

    # Merge settings: preserve identity, rewrite text, overlay snapshot site content
    current = deepcopy(dict(institute.settings or {}))
    preserved = {k: current.get(k) for k in PRESERVE_SETTING_KEYS}
    incoming = deepcopy(dict(data.get("settings") or {}))
    for key in STRIP_SETTING_KEYS:
        incoming.pop(key, None)
    incoming = _rewrite_value(incoming, tokens=tokens, name=name, brand=brand)

    merged = {**current, **incoming}
    for key, value in preserved.items():
        if key in ("demo_data_loaded_at", "demo_data_version"):
            continue
        if value is not None:
            merged[key] = value
    if preserved.get("brand_name"):
        merged["brand_name"] = preserved["brand_name"]
    else:
        merged["brand_name"] = current.get("brand_name") or ""

    tables = data.get("tables") or {}
    id_maps: dict[str, dict[str, uuid.UUID]] = {}
    counts: dict[str, int] = {}

    for table_name, model, extra_skip, fks in EXPORT_TABLES:
        existing = db.scalar(select(model.id).where(model.institute_id == institute.id).limit(1))
        rows_in = list(tables.get(table_name) or [])
        if existing is not None and not replace_catalogue:
            id_maps[table_name] = {}
            counts[table_name] = 0
            continue
        mapping: dict[str, uuid.UUID] = {}
        for payload in rows_in:
            stub = str(payload.get("_id") or "")
            body = {k: v for k, v in payload.items() if not k.startswith("_")}
            body = _rewrite_value(body, tokens=tokens, name=name, brand=brand)
            for field, ref_table in fks.items():
                raw = body.get(field)
                if raw is None or raw == "":
                    body[field] = None
                    continue
                body[field] = id_maps.get(ref_table, {}).get(str(raw))
            allowed = {c.name for c in model.__table__.columns} - SKIP_ALWAYS - extra_skip
            clean = {k: v for k, v in body.items() if k in allowed}
            clean = _coerce_row_types(model, clean)
            if table_name == "referral_codes" and clean.get("code"):
                clean["code"] = f"{institute.id.hex[:4].upper()}-{clean['code']}"[:40]
            row = model(institute_id=institute.id, **clean)
            db.add(row)
            db.flush()
            if stub:
                mapping[stub] = row.id
        id_maps[table_name] = mapping
        counts[table_name] = len(mapping)

    # Gallery ids from stubs → new media UUIDs
    gallery = merged.get("site_gallery_item_ids")
    if isinstance(gallery, list) and id_maps.get("media"):
        remapped = []
        for item in gallery:
            hit = id_maps["media"].get(str(item))
            if hit:
                remapped.append(str(hit))
        merged["site_gallery_item_ids"] = remapped

    merged["demo_data_loaded_at"] = now.isoformat()
    merged["demo_data_version"] = int(data.get("version") or SNAPSHOT_VERSION)
    institute.settings = merged
    flag_modified(institute, "settings")
    db.flush()

    return {
        "demo_data_loaded_at": merged["demo_data_loaded_at"],
        "demo_data_version": merged["demo_data_version"],
        "counts": counts,
        "snapshot_version": data.get("version"),
    }


def _row_to_dict(row: Any, skip: set[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in row.__table__.columns:
        if col.name in skip:
            continue
        value = getattr(row, col.name)
        out[col.name] = _jsonable(value)
    return out


def _clear_snapshot_tables(db: Session, institute_id: uuid.UUID) -> None:
    """Delete catalogue rows that the snapshot package owns (children first)."""
    for table_name, model, _extra, _fks in reversed(EXPORT_TABLES):
        rows = list(db.scalars(select(model).where(model.institute_id == institute_id)).all())
        for row in rows:
            db.delete(row)
        if rows:
            db.flush()


def _coerce_row_types(model: type, body: dict[str, Any]) -> dict[str, Any]:
    out = dict(body)
    for col in model.__table__.columns:
        if col.name not in out:
            continue
        value = out[col.name]
        type_name = type(col.type).__name__
        impl_name = type(getattr(col.type, "impl", col.type)).__name__
        is_dt = "Date" in type_name or "Date" in impl_name or type_name == "UTCDateTime"
        is_uuid = "Uuid" in type_name or "UUID" in type_name.upper()
        if value == "":
            if is_dt or is_uuid:
                out[col.name] = None
            continue
        if isinstance(value, str) and is_dt:
            out[col.name] = _parse_dt(value)
    return out


def _parse_dt(raw: str) -> datetime:
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _jsonable(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def _brand_tokens(institute: Institute) -> list[str]:
    tokens: list[str] = []
    for raw in (institute.name, (institute.settings or {}).get("brand_name")):
        text = str(raw or "").strip()
        if text and text not in tokens:
            tokens.append(text)
    # Common leftovers from seed scripts
    for extra in ("ABC Coaching", "ABC", "Inntt", "INNTT"):
        if extra not in tokens:
            tokens.append(extra)
    return tokens


def _rewrite_value(value: Any, *, tokens: list[str], name: str, brand: str) -> Any:
    if isinstance(value, str):
        return _rewrite_text(value, tokens=tokens, name=name, brand=brand)
    if isinstance(value, list):
        return [_rewrite_value(v, tokens=tokens, name=name, brand=brand) for v in value]
    if isinstance(value, dict):
        return {k: _rewrite_value(v, tokens=tokens, name=name, brand=brand) for k, v in value.items()}
    return value


def _rewrite_text(text: str, *, tokens: list[str], name: str, brand: str) -> str:
    out = text
    replacement = brand or name
    # Longer tokens first so "ABC Coaching" wins over "ABC"
    for token in sorted((t for t in tokens if t), key=len, reverse=True):
        if token == replacement:
            continue
        if len(token) <= 3:
            out = re.sub(rf"\b{re.escape(token)}\b", replacement, out)
        else:
            out = out.replace(token, replacement)
    out = out.replace("{{institute_name}}", name).replace("{{brand_name}}", brand)
    return out
