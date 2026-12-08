"""Institute authorization from the serving hostname and a checked membership.

``membership_for()`` is not used on this path. A body or query institute id is
never read here. The signed selection cookie is checked against the database
on every request and is ignored when it does not match the user or the host.
"""

from __future__ import annotations

import uuid

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.cookies import INSTITUTE_COOKIE
from backend.app.core.errors import AppError
from backend.app.core.security import decode_institute_context_token
from backend.app.models import Institute, InstituteMember, InstituteStatus, User
from backend.app.services.domain_names import PLATFORM_ZONE
from backend.app.services.hostname_resolver import (
    DATABASE_FAILURE,
    SERVING,
    resolve_hostname,
)

PLATFORM_HOSTS = frozenset({
    PLATFORM_ZONE,
    f"www.{PLATFORM_ZONE}",
    "localhost",
    "testserver",
    "127.0.0.1",
})


def enforce_platform_host(request: Request, db: Session) -> None:
    """Staff and Super Admin routes stay on the platform host once enforcement is on."""
    if not settings.TENANT_ENFORCEMENT:
        return
    if _kind(request, db) == "institute":
        raise AppError("NOT_FOUND", "Not found.", 404)


def authorize_member(request: Request, db: Session, user: User) -> tuple[Institute, InstituteMember]:
    kind, institute_id = _context(request, db)
    selected = _selected(request, user)
    if kind == "institute":
        if selected is not None and selected != institute_id:
            raise AppError("INSTITUTE_CONTEXT_CONFLICT", "This session is for a different institute.", 409)
        member = _membership(db, user.id, institute_id)
        if member is None:
            raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)
        institute = db.get(Institute, institute_id)
        if institute is None or institute.status == InstituteStatus.CLOSED:
            raise AppError("NOT_FOUND", "Not found.", 404)
        return institute, member
    rows = _memberships(db, user.id)
    if selected is not None:
        match = next((item for item in rows if item.institute_id == selected), None)
        if match is None:
            raise AppError("INSTITUTE_SELECTION_REQUIRED", "Choose an institute to continue.", 409)
        institute = db.get(Institute, match.institute_id)
        return institute, match
    if len(rows) == 1:
        institute = db.get(Institute, rows[0].institute_id)
        return institute, rows[0]
    if not rows:
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)
    raise AppError("INSTITUTE_SELECTION_REQUIRED", "Choose an institute to continue.", 409)


def select_membership(db: Session, user: User, institute_id: uuid.UUID) -> InstituteMember:
    member = _membership(db, user.id, institute_id)
    if member is None:
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)
    return member


def _context(request: Request, db: Session) -> tuple[str, uuid.UUID | None]:
    kind = _kind(request, db)
    if kind == "platform":
        return "platform", None
    if kind == "failure":
        raise AppError("TENANT_UNAVAILABLE", "The institute for this host could not be resolved.", 503)
    if kind != "institute":
        raise AppError("NOT_FOUND", "Not found.", 404)
    resolution = _resolution(request, db)
    return "institute", uuid.UUID(resolution.institute_id)


def _kind(request: Request, db: Session) -> str:
    host = (request.url.hostname or "").lower().rstrip(".")
    if host in PLATFORM_HOSTS:
        return "platform"
    resolution = _resolution(request, db)
    if resolution.outcome == SERVING and resolution.institute_id:
        return "institute"
    if resolution.outcome == DATABASE_FAILURE:
        return "failure"
    return "closed"


def _resolution(request: Request, db: Session):
    current = getattr(request.state, "hostname_resolution", None)
    host = (request.url.hostname or "").lower().rstrip(".")
    if current is not None and (current.outcome == DATABASE_FAILURE or current.hostname == host):
        return current
    return resolve_hostname(db, request.url.hostname or "", settings)


def _selected(request: Request, user: User) -> uuid.UUID | None:
    claims = decode_institute_context_token(request.cookies.get(INSTITUTE_COOKIE, ""))
    if claims is None or claims.get("sub") != str(user.id) or claims.get("ver") != user.token_version:
        return None
    try:
        return uuid.UUID(str(claims.get("institute_id")))
    except ValueError:
        return None


def _membership(db: Session, user_id: uuid.UUID, institute_id: uuid.UUID | None) -> InstituteMember | None:
    if institute_id is None:
        return None
    return db.scalar(
        select(InstituteMember).where(
            InstituteMember.user_id == user_id,
            InstituteMember.institute_id == institute_id,
            InstituteMember.status == "active",
        )
    )


def _memberships(db: Session, user_id: uuid.UUID) -> list[InstituteMember]:
    return list(db.scalars(
        select(InstituteMember)
        .join(Institute, Institute.id == InstituteMember.institute_id)
        .where(
            InstituteMember.user_id == user_id,
            InstituteMember.status == "active",
            Institute.status != InstituteStatus.CLOSED,
        )
        .order_by(InstituteMember.created_at.asc())
    ))
