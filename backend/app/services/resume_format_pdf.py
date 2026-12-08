"""Render a standard single-column resume PDF from plain resume text."""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field

SECTION_NAMES = (
    "objective",
    "summary",
    "profile",
    "professional summary",
    "about",
    "about me",
    "skills",
    "technical skills",
    "core competencies",
    "technologies",
    "tools",
    "experience",
    "work experience",
    "employment",
    "employment history",
    "professional experience",
    "work history",
    "education",
    "academic",
    "projects",
    "personal projects",
    "certifications",
    "certificates",
    "achievements",
    "accomplishments",
    "awards",
    "languages",
    "interests",
    "hobbies",
    "declaration",
    "references",
)

SECTION_LOOKUP = {name: name.title() if name != "skills" else "Skills" for name in SECTION_NAMES}
SECTION_LOOKUP.update(
    {
        "technical skills": "Skills",
        "core competencies": "Skills",
        "technologies": "Skills",
        "tools": "Skills",
        "work experience": "Experience",
        "employment": "Experience",
        "employment history": "Experience",
        "professional experience": "Experience",
        "work history": "Experience",
        "professional summary": "Summary",
        "about me": "Summary",
        "about": "Summary",
        "academic": "Education",
        "personal projects": "Projects",
        "certificates": "Certifications",
        "accomplishments": "Achievements",
    }
)


@dataclass
class ResumeDocument:
    name: str = ""
    contact: str = ""
    target: str = ""
    sections: list[tuple[str, list[str]]] = field(default_factory=list)


def _clean(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text or "")
    folded = folded.replace("\r\n", "\n").replace("\r", "\n")
    folded = re.sub(r"[ \t]+\n", "\n", folded)
    folded = re.sub(r"\n{3,}", "\n\n", folded)
    return folded.strip()


def _is_section(line: str) -> str | None:
    key = re.sub(r"[:\-–—]+$", "", line.strip()).strip().lower()
    key = re.sub(r"\s+", " ", key)
    if key in SECTION_LOOKUP:
        return SECTION_LOOKUP[key]
    if len(key) <= 28 and key.isupper() and key.lower() in SECTION_LOOKUP:
        return SECTION_LOOKUP[key.lower()]
    return None


def _looks_like_contact(line: str) -> bool:
    low = line.lower()
    return bool(
        re.search(r"(@|email|e-mail|phone|contact|linkedin\.com|github\.com|\+?\d[\d\s\-()]{7,})", low)
    )


def parse_resume_text(text: str, *, target: str = "") -> ResumeDocument:
    """Split resume plain text into name, contact, and titled sections."""
    lines = [ln.strip() for ln in _clean(text).split("\n")]
    lines = [ln for ln in lines if ln]
    doc = ResumeDocument(target=(target or "").strip())
    if not lines:
        return doc

    # Skip internal prep labels if present.
    while lines and (
        lines[0].lower().startswith("target role:")
        or " updated for " in lines[0].lower()
    ):
        if lines[0].lower().startswith("target role:") and not doc.target:
            doc.target = lines[0].split(":", 1)[-1].strip()
        lines = lines[1:]
    if not lines:
        return doc

    doc.name = lines[0]
    idx = 1
    contact_parts: list[str] = []
    while idx < len(lines) and not _is_section(lines[idx]):
        if _looks_like_contact(lines[idx]) or (idx == 1 and len(lines[idx]) < 120 and "@" in lines[idx]):
            contact_parts.append(lines[idx])
            idx += 1
            continue
        if idx == 1 and len(lines[idx]) < 90 and not _is_section(lines[idx]):
            # Likely a headline under the name.
            contact_parts.append(lines[idx])
            idx += 1
            continue
        break
    doc.contact = " · ".join(contact_parts)

    current = "Profile"
    body: list[str] = []
    while idx < len(lines):
        title = _is_section(lines[idx])
        if title:
            if any(part.strip() for part in body):
                doc.sections.append((current, body))
            current = title
            body = []
            idx += 1
            continue
        body.append(lines[idx])
        idx += 1
    if any(part.strip() for part in body) or not doc.sections:
        doc.sections.append((current, body or lines[idx:] or [doc.name]))
    return doc


def _esc(value: str) -> str:
    return html.escape(value or "", quote=True)


def resume_html(doc: ResumeDocument) -> str:
    """Classic single-column resume markup for PDF and on-screen preview."""
    parts = [
        '<div class="resume" style="font-family:Helvetica,Arial,sans-serif;color:#0f172a;line-height:1.4">',
    ]
    if doc.name:
        parts.append(
            f'<h1 style="text-align:center;font-size:20pt;margin:0 0 4px 0;letter-spacing:0.02em">{_esc(doc.name)}</h1>'
        )
    if doc.contact:
        parts.append(
            f'<p style="text-align:center;font-size:9pt;margin:0 0 6px 0;color:#334155">{_esc(doc.contact)}</p>'
        )
    if doc.target:
        parts.append(
            f'<p style="text-align:center;font-size:9pt;margin:0 0 10px 0;color:#475569;font-style:italic">'
            f'{_esc(doc.target)}</p>'
        )
    parts.append('<hr style="border:none;border-top:1.5px solid #0f172a;margin:0 0 8px 0"/>')
    for title, body_lines in doc.sections:
        parts.append(
            f'<h2 style="font-size:11pt;text-transform:uppercase;letter-spacing:0.08em;'
            f'border-bottom:1px solid #94a3b8;margin:14px 0 6px 0;padding-bottom:2px;color:#0f172a">'
            f"{_esc(title)}</h2>"
        )
        paragraph: list[str] = []
        for line in body_lines:
            if not line.strip():
                if paragraph:
                    parts.append(
                        f'<p style="font-size:10pt;margin:0 0 6px 0;color:#1e293b">{_esc(" ".join(paragraph))}</p>'
                    )
                    paragraph = []
                continue
            if line.lstrip().startswith(("•", "-", "*", "–", "—")):
                if paragraph:
                    parts.append(
                        f'<p style="font-size:10pt;margin:0 0 6px 0;color:#1e293b">{_esc(" ".join(paragraph))}</p>'
                    )
                    paragraph = []
                bullet = re.sub(r"^[\s•\-\*–—]+", "", line).strip()
                parts.append(
                    f'<p style="font-size:10pt;margin:0 0 3px 12px;color:#1e293b">• {_esc(bullet)}</p>'
                )
            else:
                paragraph.append(line.strip())
        if paragraph:
            parts.append(
                f'<p style="font-size:10pt;margin:0 0 6px 0;color:#1e293b">{_esc(" ".join(paragraph))}</p>'
            )
    parts.append("</div>")
    return "\n".join(parts)


def standard_resume_pdf(text: str, *, target: str = "") -> bytes:
    """Create a letter-size PDF with a standard resume layout."""
    import io

    import pymupdf

    doc = parse_resume_text(text, target=target)
    markup = resume_html(doc)
    bio = io.BytesIO()
    writer = pymupdf.DocumentWriter(bio)
    story = pymupdf.Story(html=markup)
    mediabox = pymupdf.paper_rect("letter")
    where = pymupdf.Rect(48, 42, 564, 750)

    def rectfn(_num, _filled):
        # One content box per letter page; Identity keeps Story coordinates as-is.
        return mediabox, where, pymupdf.Identity

    story.write(writer, rectfn)
    writer.close()
    data = bio.getvalue()
    if not data.startswith(b"%PDF"):
        raise RuntimeError("standard resume PDF render failed")
    return data


def render_resume_pdf(text: str, *, target: str = "") -> bytes:
    """Prefer the formatted resume PDF; fall back to plain multi-page text PDF."""
    try:
        return standard_resume_pdf(text, target=target)
    except Exception:
        from backend.app.services import resume_service

        return resume_service.full_text_pdf(text)
