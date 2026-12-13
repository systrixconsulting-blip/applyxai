"""One-shot / upgradeable dummy campus content from the committed snapshot package.

UI copy says “dummy data” only. Refresh the package with
``scripts/export_campus_demo_snapshot.py --email <template-owner>``.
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


def loaded_version(institute: Institute) -> int:
    settings = institute.settings or {}
    try:
        return int(settings.get(FLAG_VERSION) or 0)
    except (TypeError, ValueError):
        return 0


def load_demo_data(db: Session, institute: Institute, *, path: Path | None = None) -> dict:
    """Import the dummy snapshot. Allows one upgrade when the package version is newer."""
    data = snapshot.load_snapshot_file(path)
    package_version = int(data.get("version") or 1)
    current = loaded_version(institute)
    already = demo_loaded(institute)

    if already and current >= package_version:
        raise AppError(
            "DEMO_DATA_ALREADY_LOADED",
            "Dummy data was already loaded for this campus. Edit or delete items as needed.",
            409,
        )

    replace = already and current < package_version
    return snapshot.apply_snapshot(
        db, institute, data, path=path, replace_catalogue=replace,
    )
