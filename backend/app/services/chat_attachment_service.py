"""Store and authorize chat file/image attachments for Career Connect."""

from __future__ import annotations

import uuid
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.core.errors import AppError

ALLOWED_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
    "application/msword": ".doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}
MAX_BYTES = 10 * 1024 * 1024


def _root() -> Path:
    return Path(get_settings().STORAGE_DIR).resolve() / "chat_attachments"


def save_attachment(
    *,
    channel: str,
    thread_id: uuid.UUID,
    filename: str,
    content_type: str,
    data: bytes,
) -> dict:
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_MIME:
        raise AppError("UNSUPPORTED_TYPE", "That file type is not allowed in chat.", 422)
    if len(data) > MAX_BYTES:
        raise AppError("FILE_TOO_LARGE", "Attachments must be 10 MB or smaller.", 422)
    if not data:
        raise AppError("VALIDATION_ERROR", "Empty file.", 422)

    safe_name = Path(filename or "file").name[:180] or "file"
    ext = ALLOWED_MIME[mime]
    file_id = uuid.uuid4()
    rel = f"{channel}/{thread_id}/{file_id}{ext}"
    path = _root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {
        "attachment_id": str(file_id),
        "filename": safe_name,
        "mime": mime,
        "size": len(data),
        "storage_path": rel.replace("\\", "/"),
    }


def absolute_path(rel: str) -> Path:
    root = _root()
    path = (root / rel).resolve()
    if not str(path).startswith(str(root)) or not path.is_file():
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    return path
