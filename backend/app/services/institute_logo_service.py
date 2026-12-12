"""Campus images for white label: logo, favicon, and campus page banner.

Files live under STORAGE_DIR and are served from public, same-origin URLs, because students, staff, the
sign-in page and the campus home page all show them. The URL is stored in the institute's settings
(``logo_url`` / ``favicon_url`` / ``site_banner_url``), so everything that already renders those
settings keeps working.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from backend.app.core.config import get_settings
from backend.app.core.errors import AppError
from backend.app.models import Institute

MIME_BY_EXT = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "ico": "image/x-icon",
}

# kind -> (storage folder, public path segment, max bytes, label for messages)
KINDS: dict[str, tuple[str, str, int, str]] = {
    "logo": ("institute_logos", "logo", 2 * 1024 * 1024, "Logo"),
    "banner": ("institute_banners", "banner", 4 * 1024 * 1024, "Banner"),
    "favicon": ("institute_favicons", "favicon", 512 * 1024, "Favicon"),
}
MAX_BYTES = KINDS["logo"][2]


def _kind(kind: str) -> tuple[str, str, int, str]:
    return KINDS[kind]


def _root() -> Path:
    return Path(get_settings().STORAGE_DIR).resolve()


def _sniff_ext(data: bytes) -> str | None:
    """Trust the bytes, not the filename or declared type. SVG is refused on purpose: it can carry script."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    # ICO / CUR — common for browser tab icons.
    if len(data) >= 4 and data[0:2] == b"\x00\x00" and data[2:4] in (b"\x01\x00", b"\x02\x00"):
        return "ico"
    return None


def public_url(institute_id: uuid.UUID, version: str, kind: str = "logo") -> str:
    return f"/api/institute/{_kind(kind)[1]}/{institute_id}?v={version}"


def own_url_prefix(kind: str = "logo") -> str:
    return f"/api/institute/{_kind(kind)[1]}/"


def is_own_upload_url(institute_id: uuid.UUID, value: str, kind: str = "logo") -> bool:
    pattern = re.compile(rf"^/api/institute/{_kind(kind)[1]}/(?P<id>[0-9a-fA-F-]{{36}})(?:\?v=[0-9a-f]{{1,16}})?$")
    match = pattern.match(value or "")
    if match is None:
        return False
    try:
        return uuid.UUID(match.group("id")) == institute_id
    except ValueError:
        return False


def image_path(institute_id: uuid.UUID, kind: str = "logo") -> Path | None:
    folder = (_root() / _kind(kind)[0]).resolve()
    for ext in MIME_BY_EXT:
        path = (folder / f"{institute_id}.{ext}").resolve()
        if folder in path.parents and path.is_file():
            return path
    return None


def logo_path(institute_id: uuid.UUID) -> Path | None:
    return image_path(institute_id, "logo")


def media_type_of(path: Path) -> str:
    return MIME_BY_EXT.get(path.suffix.lstrip(".").lower(), "application/octet-stream")


def _remove_files(institute_id: uuid.UUID, kind: str) -> None:
    folder = _root() / _kind(kind)[0]
    for ext in MIME_BY_EXT:
        try:
            (folder / f"{institute_id}.{ext}").unlink(missing_ok=True)
        except OSError:
            pass


async def save_image(institute: Institute, upload: UploadFile, kind: str) -> str:
    """Store the file and return the public URL to keep in the matching setting."""
    folder_name, _segment, limit, label = _kind(kind)
    data = await upload.read(limit + 1)
    if not data:
        raise AppError(f"{kind.upper()}_FILE_INVALID", "That file is empty.", 422)
    if len(data) > limit:
        size_label = f"{limit // (1024 * 1024)} MB" if limit >= 1024 * 1024 else f"{limit // 1024} KB"
        raise AppError(f"{kind.upper()}_FILE_TOO_LARGE", f"{label} must be {size_label} or smaller.", 413)
    ext = _sniff_ext(data)
    if ext is None:
        formats = "PNG, JPG, WebP, GIF or ICO" if kind == "favicon" else "PNG, JPG, WebP or GIF"
        raise AppError(f"{kind.upper()}_FILE_INVALID", f"{label} must be a {formats} image.", 422)
    _remove_files(institute.id, kind)  # a different extension from the previous upload must not linger
    folder = _root() / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{institute.id}.{ext}").write_bytes(data)
    return public_url(institute.id, hashlib.sha256(data).hexdigest()[:10], kind)


def delete_image(institute: Institute, kind: str) -> None:
    _remove_files(institute.id, kind)


async def save_logo(institute: Institute, upload: UploadFile) -> str:
    return await save_image(institute, upload, "logo")


def delete_logo(institute: Institute) -> None:
    delete_image(institute, "logo")
