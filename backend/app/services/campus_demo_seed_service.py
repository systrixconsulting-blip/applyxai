"""One-shot dummy campus content from the committed snapshot package.

UI copy says “sample / dummy data” only. The snapshot file is the source of truth;
refresh it with ``scripts/export_campus_demo_snapshot.py``.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.institute import Institute
from backend.app.services import campus_demo_snapshot as snapshot

FLAG_LOADED_AT = "demo_data_loaded_at"
FLAG_VERSION = "demo_data_version"


def demo_loaded(institute: Institute) -> bool:
    settings = institute.settings or {}
    return bool(str(settings.get(FLAG_LOADED_AT) or "").strip())


def load_demo_data(db: Session, institute: Institute, *, path: Path | None = None) -> dict:
    """Import the dummy snapshot once. Raises if already loaded or package missing."""
    if demo_loaded(institute):
        raise AppError(
            "DEMO_DATA_ALREADY_LOADED",
            "Dummy data was already loaded for this campus. Edit or delete items as needed.",
            409,
        )
    return snapshot.apply_snapshot(db, institute, path=path)
