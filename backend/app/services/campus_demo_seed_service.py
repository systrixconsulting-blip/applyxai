"""Dummy campus content from the committed snapshot package.

UI copy says “dummy data” only. Institutes can reload anytime; each load replaces
the snapshot-owned catalogue and overlays site settings. Refresh the package with
``scripts/export_campus_demo_snapshot.py --email <template-owner>``.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.models.institute import Institute
from backend.app.services import campus_demo_snapshot as snapshot

FLAG_LOADED_AT = "demo_data_loaded_at"
FLAG_VERSION = "demo_data_version"


def demo_loaded(institute: Institute) -> bool:
    settings = institute.settings or {}
    return bool(str(settings.get(FLAG_LOADED_AT) or "").strip())


def loaded_version(institute: Institute) -> int:
    settings = institute.settings or {}
    try:
        return int(settings.get(FLAG_VERSION) or 0)
    except (TypeError, ValueError):
        return 0


def load_demo_data(db: Session, institute: Institute, *, path: Path | None = None) -> dict:
    """Import the dummy snapshot. Always allowed; replaces prior snapshot catalogue."""
    data = snapshot.load_snapshot_file(path)
    return snapshot.apply_snapshot(
        db, institute, data, path=path, replace_catalogue=True,
    )
