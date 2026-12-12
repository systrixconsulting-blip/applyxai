"""Request dependencies: the authenticated user or agent device, admin guard, and client identity."""

import uuid

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from backend.app.core.cookies import ACCESS_COOKIE
from backend.app.core.database import get_db
from backend.app.core.errors import AppError
from backend.app.core.security import decode_access_token
from backend.app.models import AgentDevice, User
from backend.app.services import agent_service
from backend.app.services.email_service import EmailSender, get_email_sender


def _unauthorized() -> AppError:
    return AppError("UNAUTHORIZED", "Please log in to continue.", 401)


def _access_token_from_request(request: Request) -> str:
    """Cookie session for the web SPA; Authorization Bearer for Career Connect / mobile."""
    raw = (request.cookies.get(ACCESS_COOKIE) or "").strip()
    if raw:
        return raw
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and token.strip():
        return token.strip()
    return ""


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    claims = decode_access_token(_access_token_from_request(request))
    if claims is None:
        raise _unauthorized()
    try:
        user = db.get(User, uuid.UUID(claims["sub"]))
    except ValueError:
        raise _unauthorized()
    if user is None or not user.is_active or claims["ver"] != user.token_version:
        raise _unauthorized()
    return user


def is_mobile_client(request: Request) -> bool:
    return (request.headers.get("X-Client") or "").strip().lower() in {
        "career-connect",
        "career_connect",
        "mobile",
    }


def get_current_device(request: Request, db: Session = Depends(get_db)) -> AgentDevice:
    """The desktop agent calling with `Authorization: Bearer <device token>`. Never reads cookies."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    device = agent_service.authenticate(db, token.strip()) if scheme.lower() == "bearer" else None
    if device is None:
        raise AppError("DEVICE_UNAUTHORIZED",
                       "This computer isn't connected to ApplyXAI. Use Connect in the desktop app or run `python -m agent connect --preset live`.", 401)
    return device


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)
    return user


def require_staff_member(
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> tuple[User, "StaffMember"]:
    from backend.app.models import StaffMember
    from backend.app.services import staff_service

    member = staff_service.active_membership(db, user.id)
    if member is None:
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)
    return user, member


def require_staff_permission(permission: str):
    def _dep(ctx: tuple[User, "StaffMember"] = Depends(require_staff_member)) -> tuple[User, "StaffMember"]:
        from backend.app.services import staff_service
        user, member = ctx
        staff_service.require_permission(member, permission)
        return user, member
    return _dep


def require_platform_host(request: Request, db: Session = Depends(get_db)) -> None:
    from backend.app.services.tenant_context import enforce_platform_host
    enforce_platform_host(request, db)


def require_institute_member(
    request: Request,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> tuple[User, "Institute", "InstituteMember"]:
    from backend.app.core.config import settings
    if settings.TENANT_ENFORCEMENT:
        from backend.app.services.tenant_context import authorize_member
        institute, member = authorize_member(request, db, user)
    else:
        from backend.app.services.institute_service import membership_for
        institute, member = membership_for(db, user)
    return user, institute, member


def require_partner(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services.partner_service import partner_for
    return user, partner_for(db, user)


def get_mailer(db: Session = Depends(get_db)) -> EmailSender:
    return get_email_sender(db)


def client_ip(request: Request) -> str:
    # Behind Nginx, run uvicorn with --proxy-headers so this is the real client address.
    return request.client.host if request.client else "unknown"
