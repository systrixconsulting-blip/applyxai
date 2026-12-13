"""Institute course media uploads: cover image, intro video, brochure PDF."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from backend.app.core.config import get_settings
from backend.app.core.errors import AppError

_KIND_LIMITS = {
    "image": (5 * 1024 * 1024, "Cover image", frozenset({"png", "jpg", "webp", "gif"})),
    "video": (80 * 1024 * 1024, "Video", frozenset({"mp4", "webm"})),
    "pdf": (15 * 1024 * 1024, "PDF", frozenset({"pdf"})),
}

_MIME = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "pdf": "application/pdf",
}


def _root() -> Path:
    return Path(get_settings().STORAGE_DIR).resolve() / "campus_course_media"


def _sniff(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:4] == b"%PDF":
        return "pdf"
    # MP4 / ISO BMFF — ftyp box
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


def public_url(institute_id: uuid.UUID, file_id: str, ext: str) -> str:
    return f"/api/institute/campus/media/{institute_id}/{file_id}.{ext}"


def media_path(institute_id: uuid.UUID, filename: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-fA-F-]{36}\.(png|jpg|webp|gif|mp4|webm|pdf)", filename or ""):
        return None
    folder = (_root() / str(institute_id)).resolve()
    path = (folder / filename).resolve()
    if folder not in path.parents or not path.is_file():
        return None
    return path


def media_type_of(path: Path) -> str:
    return _MIME.get(path.suffix.lstrip(".").lower(), "application/octet-stream")


def storage_used_bytes(institute_id: uuid.UUID) -> int:
    folder = _root() / str(institute_id)
    if not folder.is_dir():
        return 0
    total = 0
    for path in folder.rglob("*"):
        if path.is_file():
            try:
                total += path.stat().st_size
            except OSError:
                continue
    return total


def storage_used_mb(institute_id: uuid.UUID) -> int:
    return int(storage_used_bytes(institute_id) / (1024 * 1024))


async def save_upload(institute_id: uuid.UUID, upload: UploadFile, kind: str) -> dict:
    if kind not in _KIND_LIMITS:
        raise AppError("VALIDATION", "kind must be image, video, or pdf.", 422)
    limit, label, allowed = _KIND_LIMITS[kind]
    data = await upload.read(limit + 1)
    if not data:
        raise AppError("MEDIA_FILE_INVALID", f"{label} file is empty.", 422)
    if len(data) > limit:
        mb = max(1, limit // (1024 * 1024))
        raise AppError("MEDIA_FILE_TOO_LARGE", f"{label} must be {mb} MB or smaller.", 413)
    ext = _sniff(data)
    if ext is None or ext not in allowed:
        raise AppError(
            "MEDIA_FILE_INVALID",
            f"{label} must be one of: {', '.join(sorted(allowed))}.",
            422,
        )
    file_id = str(uuid.uuid4())
    folder = _root() / str(institute_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{file_id}.{ext}"
    path.write_bytes(data)
    url = public_url(institute_id, file_id, ext)
    return {"url": url, "kind": kind, "ext": ext, "bytes": len(data)}
