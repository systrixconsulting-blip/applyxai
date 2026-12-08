"""
Resume storage. Files live at STORAGE_DIR/resumes/<user_id>/<uuid>.<ext>; the uploaded name
is kept for display only and never touches the filesystem path.
"""

import hashlib
import io
import logging
import os
import re
import unicodedata
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.errors import AppError
from backend.app.models import Resume, User
from backend.app.services import usage_service

log = logging.getLogger(__name__)

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME_BY_TYPE = {"pdf": PDF_MIME, "docx": DOCX_MIME}
# Browsers/OSes sometimes send a generic type; anything else contradicting the extension is rejected.
_GENERIC_MIME = {"", "application/octet-stream", "binary/octet-stream"}
_CHUNK = 64 * 1024


def _invalid(message: str) -> AppError:
    return AppError("INVALID_FILE", message, status_code=422)


def safe_display_name(filename: str | None) -> str:
    name = re.split(r"[\\/]", filename or "")[-1]
    name = unicodedata.normalize("NFKC", name)
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C").strip(" .")
    name = re.sub(r"\s+", " ", name)
    return name[-255:] or "resume"


def _extension(filename: str) -> str:
    return os.path.splitext(filename)[1].lower().lstrip(".")


def _looks_like_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF-")


def _looks_like_docx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
    except (zipfile.BadZipFile, ValueError):
        return False
    # vbaProject.bin means macros (a .docm renamed to .docx).
    return "[Content_Types].xml" in names and "word/document.xml" in names and "word/vbaProject.bin" not in names


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    buf = bytearray()
    while chunk := await upload.read(_CHUNK):
        buf += chunk
        if len(buf) > limit:
            raise AppError("FILE_TOO_LARGE", f"Resumes must be {limit // (1024 * 1024)} MB or smaller", status_code=413)
    return bytes(buf)


def _storage_root() -> Path:
    return Path(get_settings().STORAGE_DIR).resolve()


def absolute_path(resume: Resume) -> Path:
    root = _storage_root()
    path = (root / resume.storage_path).resolve()
    if root not in path.parents:
        raise AppError("NOT_FOUND", "Resume not found", status_code=404)
    return path


def list_resumes(db: Session, user: User) -> list[Resume]:
    return list(db.scalars(
        select(Resume).where(Resume.user_id == user.id).order_by(Resume.is_default.desc(), Resume.created_at.desc())
    ))


def get_resume(db: Session, user: User, resume_id: uuid.UUID) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id))
    if resume is None:
        raise AppError("NOT_FOUND", "Resume not found", status_code=404)
    return resume


def counts_toward_plan_limit(resume: Resume) -> bool:
    """Per-job generated copies are stored for application history, not user library slots."""
    if (resume.ai_metadata or {}).get("generated_by") in ("ai", "automation", "preparation"):
        return False
    return True


def _pdf_safe_line(line: str, *, width: int = 95) -> list[str]:
    """Fold one logical line into PDF-safe ASCII chunks for Helvetica."""
    folded = unicodedata.normalize("NFKD", line or "")
    folded = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in folded)
    folded = re.sub(r" +", " ", folded).strip()
    if not folded:
        return [" "]
    return [folded[i:i + width] for i in range(0, len(folded), width)] or [" "]


def text_pdf(lines: list[str]) -> bytes:
    """Render lines as a text PDF (multi-page when needed)."""
    return full_text_pdf("\n".join(lines or []))


def resume_pdf(text: str, *, target: str = "") -> bytes:
    """Standard-format resume PDF when possible; plain text PDF as fallback."""
    from backend.app.services.resume_format_pdf import render_resume_pdf

    return render_resume_pdf(text, target=target)


def full_text_pdf(text: str, *, max_pages: int = 8, lines_per_page: int = 48) -> bytes:
    """Multi-page text PDF from a full resume body. Content is Helvetica-safe ASCII only."""
    wrapped: list[str] = []
    for raw in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        wrapped.extend(_pdf_safe_line(raw))
    if not wrapped:
        wrapped = [" "]
    wrapped = wrapped[: max_pages * lines_per_page]
    pages = [wrapped[i:i + lines_per_page] for i in range(0, len(wrapped), lines_per_page)] or [[" "]]

    def page_stream(page_lines: list[str]) -> bytes:
        commands = ["BT", "/F1 10 Tf", "50 770 Td", "14 TL"]
        for index, line in enumerate(page_lines):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if index:
                commands.append("T*")
            commands.append(f"({escaped}) Tj")
        commands.append("ET")
        return ("\n".join(commands) + "\n").encode("ascii")

    # Object layout: 1=Catalog, 2=Pages, 3=Font, then pairs of Page + Contents per page.
    objects: list[bytes] = []
    page_refs: list[int] = []
    objects.append(b"")  # placeholder catalog
    objects.append(b"")  # placeholder pages
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for page_lines in pages:
        stream = page_stream(page_lines)
        page_obj_num = len(objects) + 1
        content_obj_num = page_obj_num + 1
        page_refs.append(page_obj_num)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_obj_num} 0 R "
            f"/Resources << /Font << /F1 3 0 R >> >> >>".encode("ascii")
        )
        objects.append(b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream")
    kids = " ".join(f"{num} 0 R" for num in page_refs)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_refs)} >>".encode("ascii")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def save_generated_pdf(db: Session, user: User, *, filename: str, data: bytes, name: str, metadata: dict) -> Resume:
    """Store a generated PDF beside the candidate's private resumes. Does not commit."""
    from backend.app.services.resume_malware_scan import scan_resume_bytes

    if not _looks_like_pdf(data):
        raise AppError("INVALID_FILE", "Generated resume is not a PDF", 500)
    scan_resume_bytes(data)
    rel = f"resumes/{user.id}/{uuid.uuid4().hex}.pdf"
    path = _storage_root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    resume = Resume(
        user_id=user.id, name=name[:255], filename=safe_display_name(filename), storage_path=rel,
        file_type="pdf", file_size=len(data), sha256=hashlib.sha256(data).hexdigest(), is_default=False,
        ai_metadata=metadata,
    )
    db.add(resume)
    db.flush()
    return resume


def resumes_counting_toward_limit(db: Session, user_id: uuid.UUID) -> int:
    rows = db.scalars(select(Resume).where(Resume.user_id == user_id)).all()
    return sum(1 for r in rows if counts_toward_plan_limit(r))


async def upload_resume(
    db: Session,
    user: User,
    upload: UploadFile,
    name: str | None = None,
    *,
    counts_against_plan: bool = True,
) -> Resume:
    if counts_against_plan:
        usage_service.ensure_can_create_resume(db, user.id)
    library_count = resumes_counting_toward_limit(db, user.id) if counts_against_plan else 0

    display = safe_display_name(upload.filename)
    file_type = _extension(display)
    if file_type not in MIME_BY_TYPE:
        raise _invalid("Only PDF and DOCX resumes are supported")
    declared = (upload.content_type or "").split(";")[0].strip().lower()
    if declared not in _GENERIC_MIME and declared != MIME_BY_TYPE[file_type]:
        raise _invalid("The file type does not match its extension")

    data = await _read_limited(upload, get_settings().MAX_RESUME_BYTES)
    if not data:
        raise _invalid("The file is empty")
    if not (_looks_like_pdf(data) if file_type == "pdf" else _looks_like_docx(data)):
        raise _invalid(f"The file is not a valid {file_type.upper()} document")

    from backend.app.services.resume_malware_scan import scan_resume_bytes

    scan_resume_bytes(data)

    rel = f"resumes/{user.id}/{uuid.uuid4().hex}.{file_type}"
    path = _storage_root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    label = (name or "").strip()[:255] or os.path.splitext(display)[0][:255] or "Resume"
    # Per-job copies must not become the default; that unique slot already belongs to the master.
    make_default = counts_against_plan and library_count == 0
    resume = Resume(user_id=user.id, name=label, filename=display, storage_path=rel, file_type=file_type,
                    file_size=len(data), sha256=hashlib.sha256(data).hexdigest(), is_default=make_default)
    db.add(resume)
    if counts_against_plan:
        usage_service.increment(db, user.id, resumes_created=1)
    try:
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    db.refresh(resume)
    return resume


def rename_resume(db: Session, user: User, resume_id: uuid.UUID, name: str) -> Resume:
    resume = get_resume(db, user, resume_id)
    resume.name = name
    db.commit()
    db.refresh(resume)
    return resume


def set_default(db: Session, user: User, resume_id: uuid.UUID) -> Resume:
    resume = get_resume(db, user, resume_id)
    if not resume.is_default:
        # Clear first: the partial unique index allows only one default per user.
        db.execute(update(Resume).where(Resume.user_id == user.id, Resume.is_default.is_(True))
                   .values(is_default=False))
        db.flush()
        resume.is_default = True
        db.commit()
    db.refresh(resume)
    return resume


async def apply_style_and_save(
    db: Session,
    user: User,
    resume_id: uuid.UUID,
    template_id: str,
    *,
    application_id: uuid.UUID | None = None,
) -> Resume:
    from backend.app.services import application_service, resume_text_service
    from backend.app.services.resume_templates import get_template, normalize_template_id

    style_id = normalize_template_id(template_id)
    source = get_resume(db, user, resume_id)
    src_path = absolute_path(source)
    text = resume_text_service.extract_text(src_path, source.file_type)
    tmp = src_path.parent / f"styled-{uuid.uuid4().hex}.docx"
    resume_text_service.render_tailored_docx(
        src_path, {}, tmp, resume_text=text, template_id=style_id,
    )
    data = tmp.read_bytes()
    label = f"{source.name} ({get_template(style_id).name})"[:255]
    file_stub = re.sub(r"[^\w\s.-]+", "", label).strip().replace(" ", "_") or "resume"
    upload = UploadFile(filename=f"{file_stub}.docx", file=io.BytesIO(data))
    new_resume = await upload_resume(db, user, upload, name=label)
    new_resume.ai_metadata = {
        "generated_by": "style",
        "source_resume_id": str(resume_id),
        "template_id": style_id,
        "template_name": get_template(style_id).name,
    }
    if application_id is not None:
        application_service.attach_generated_resume(db, user.id, application_id, new_resume.id)
    db.commit()
    db.refresh(new_resume)
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    return new_resume


def delete_resume(db: Session, user: User, resume_id: uuid.UUID) -> None:
    resume = get_resume(db, user, resume_id)
    path = absolute_path(resume)
    was_default = resume.is_default
    db.delete(resume)
    db.flush()
    if was_default:
        newest = db.scalar(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc()))
        if newest is not None:
            newest.is_default = True
    db.commit()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        log.warning("Could not delete resume file for resume %s", resume_id)
