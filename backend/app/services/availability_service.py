"""Candidate Away / Available mode — pauses automation until the candidate returns."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import User


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_away(db: Session, user_id: uuid.UUID) -> bool:
    user = db.get(User, user_id)
    return bool(user and user.away_mode)


def availability_out(user: User) -> dict:
    return {
        "away": bool(user.away_mode),
        "away_changed_at": user.away_changed_at.isoformat() if user.away_changed_at else None,
    }


def set_away(db: Session, user: User, away: bool) -> dict:
    was = bool(user.away_mode)
    user.away_mode = bool(away)
    user.away_changed_at = _now()
    db.flush()

    if was != user.away_mode:
        _notify_toggle(db, user)
        from backend.app.services import mobile_push_service

        mobile_push_service.notify_user(
            db,
            user.id,
            title="Away mode" if user.away_mode else "You're available",
            body=(
                "Automatic job runs are paused while you are away."
                if user.away_mode
                else "Automatic job runs will resume."
            ),
            data={
                "link": "/app/settings",
                "deeplink": "careerconnect://home",
                "event": "away_changed",
            },
        )
    return availability_out(user)


def require_not_away(db: Session, user_id: uuid.UUID) -> None:
    if is_away(db, user_id):
        raise AppError(
            "CANDIDATE_AWAY",
            "This candidate is away. Automation is paused until they mark themselves available.",
            409,
        )


def _notify_toggle(db: Session, user: User) -> None:
    from backend.app.services.notification_service import notify
    from backend.app.services import support_service

    name = f"{user.first_name} {user.last_name}".strip() or user.email
    title = f"{name} is away" if user.away_mode else f"{name} is available"
    body = (
        "All automatic runs are paused."
        if user.away_mode
        else "Automatic runs can resume."
    )
    for agent in support_service.assigned_agents(db, user.id):
        notify(db, agent.id, "support_message", title, body, f"/internal/candidates/{user.id}")

    from sqlalchemy import select

    from backend.app.models import InstituteMember
    from backend.app.services import institute_service

    campus = institute_service.managed_institute_for_user(db, user.id)
    if campus is None:
        return
    members = db.scalars(
        select(InstituteMember).where(InstituteMember.institute_id == campus.id).limit(20)
    ).all()
    for member in members:
        notify(db, member.user_id, "support_message", title, body, "/institute/students")
