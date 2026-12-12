from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from backend.app.api.deps import client_ip, get_current_user, get_mailer, is_mobile_client
from backend.app.core.cookies import REFRESH_COOKIE, clear_session_cookies, set_session_cookies
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, error_response, ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.schemas.auth import (
    EmailIn, LoginIn, RegisterIn, ResetPasswordIn, TokenIn, TwoFactorCodeIn, TwoFactorDisableIn, TwoFactorLoginIn,
)
from backend.app.services import auth_service
from backend.app.services import platform_settings_service as ps
from backend.app.services.workspace import user_payload
from backend.app.services.email_service import (
    EmailSender, account_exists_email, password_reset_email, verification_email,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_CHECK_EMAIL = "If that address can receive email, a message is on its way. Please check your inbox."


def _user(db: Session, user: User) -> dict:
    return user_payload(db, user)


class RefreshTokenIn(BaseModel):
    refresh_token: str = Field(default="", max_length=500)


async def _optional_refresh_token(request: Request) -> str:
    """Body refresh token for Career Connect; empty when the SPA uses cookies only."""
    try:
        payload = await request.json()
    except Exception:
        return ""
    if not isinstance(payload, dict):
        return ""
    try:
        return RefreshTokenIn.model_validate(payload).refresh_token.strip()
    except ValidationError:
        return str(payload.get("refresh_token") or "").strip()


def _session_payload(db: Session, session, *, mobile: bool) -> dict:
    data = {"user": _user(db, session.user)}
    if mobile:
        data["access_token"] = session.access_token
        data["refresh_token"] = session.refresh_token
    return data


def _campus_only(db: Session, request: Request, session) -> None:
    """Sign-in on a campus address is for that campus only. A refused session is closed again."""
    from backend.app.services import institute_service

    try:
        institute_service.campus_login_guard(db, request.url.hostname or "", session.user)
    except AppError:
        auth_service.logout(db, session.refresh_token)
        raise


@router.post("/register", status_code=202, summary="Create an account and send a verification email")
def register(body: RegisterIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
             limiter: RateLimiter = Depends(get_rate_limiter), mailer: EmailSender = Depends(get_mailer)):
    limiter.hit("10/hour", "register", client_ip(request))
    referral = body.referral_code or request.cookies.get("ax_partner_ref", "")
    candidate_ref = request.cookies.get("ax_cand_ref", "")
    user, token = auth_service.register(
        db, body.email, body.password, body.first_name, body.last_name,
        account_type=body.account_type, institute_name=body.institute_name, contact_name=body.contact_name,
        phone=body.phone, gstin=body.gstin, pan_number=body.pan_number, organization=body.organization,
        referral_code=referral, candidate_referral_code=candidate_ref,
        preferred_subdomain=body.preferred_subdomain, agreed=body.agreed,
    )
    if user is None:
        background.add_task(mailer.send, account_exists_email(auth_service.normalize_email(body.email), db))
    elif token:
        background.add_task(mailer.send, verification_email(user.email, token, db))
    # Identical answer whether or not the email was already registered.
    if not ps.get_effective_auth(db).require_verification:
        return ok({"message": "You can log in now.", "verification_required": False})
    return ok({"message": _CHECK_EMAIL, "verification_required": True})


@router.post("/login", summary="Log in; sets HttpOnly session cookies")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db),
          limiter: RateLimiter = Depends(get_rate_limiter)):
    # Default stays strict (5/min IP, 10/hour email). Acceptance stacks may set
    # AUTH_LOGIN_RATE_RELAXED=1 for serial multi-identity browser/perf suites.
    import os as _os
    relaxed = (_os.environ.get("AUTH_LOGIN_RATE_RELAXED", "").strip() in {"1", "true", "yes"})
    limiter.hit("60/minute" if relaxed else "5/minute", "login-ip", client_ip(request))
    limiter.hit("120/hour" if relaxed else "10/hour", "login-email", auth_service.normalize_email(body.email))
    result = auth_service.login(db, body.email, body.password)
    if isinstance(result, auth_service.TwoFactorChallenge):
        return ok({"requires_2fa": True, "challenge_token": result.challenge_token})
    _campus_only(db, request, result)
    mobile = is_mobile_client(request)
    if not mobile:
        set_session_cookies(response, result.access_token, result.refresh_token)
    return ok(_session_payload(db, result, mobile=mobile))


@router.post("/login/2fa", summary="Complete login with an authenticator code")
def login_two_factor(body: TwoFactorLoginIn, request: Request, response: Response, db: Session = Depends(get_db),
                     limiter: RateLimiter = Depends(get_rate_limiter)):
    limiter.hit("10/minute", "login-2fa-ip", client_ip(request))
    session = auth_service.complete_two_factor_login(db, body.challenge_token, body.code)
    _campus_only(db, request, session)
    mobile = is_mobile_client(request)
    if not mobile:
        set_session_cookies(response, session.access_token, session.refresh_token)
    return ok(_session_payload(db, session, mobile=mobile))


@router.post("/2fa/setup", summary="Start TOTP setup (returns secret + otpauth URI)")
def two_factor_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import two_factor_service as tfa

    payload = tfa.begin_setup(user)
    db.commit()
    return ok(payload)


@router.post("/2fa/enable", summary="Confirm TOTP setup with a valid code")
def two_factor_enable(body: TwoFactorCodeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import two_factor_service as tfa

    tfa.confirm_setup(db, user, body.code)
    db.commit()
    return ok({"totp_enabled": True})


@router.post("/2fa/disable", summary="Turn off TOTP (password + current code required)")
def two_factor_disable(body: TwoFactorDisableIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import two_factor_service as tfa

    tfa.disable(db, user, body.password, body.code)
    db.commit()
    return ok({"totp_enabled": False})


@router.post("/refresh", summary="Rotate the session using the refresh cookie or mobile refresh token")
async def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("30/minute", "refresh", client_ip(request))
    mobile = is_mobile_client(request)
    try:
        raw = await _optional_refresh_token(request) or (request.cookies.get(REFRESH_COOKIE) or "")
        raw = raw.strip()
        if not raw:
            raise auth_service.SESSION_EXPIRED()
        session = auth_service.refresh(db, raw)
    except AppError as exc:
        failed = error_response(exc.status_code, exc.code, exc.message)
        if not mobile:
            clear_session_cookies(failed)
        return failed
    if not mobile:
        set_session_cookies(response, session.access_token, session.refresh_token)
    return ok(_session_payload(db, session, mobile=mobile))


@router.post("/logout", summary="End this session")
async def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    mobile = is_mobile_client(request)
    raw = await _optional_refresh_token(request) or (request.cookies.get(REFRESH_COOKIE) or "")
    auth_service.logout(db, raw.strip() or None)
    if not mobile:
        clear_session_cookies(response)
    return ok({"message": "Logged out."})


@router.post("/logout-all", summary="End every session of the current user")
def logout_all(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.revoke_all_sessions(db, user.id)
    db.commit()
    clear_session_cookies(response)
    return ok({"message": "Logged out of all devices."})


@router.get("/me", summary="The logged-in user")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"user": _user(db, user)})


@router.post("/verify-email", summary="Confirm an email address with the emailed token")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db),
                 limiter: RateLimiter = Depends(get_rate_limiter)):
    limiter.hit("20/hour", "verify-email", client_ip(request))
    user = auth_service.verify_email(db, body.token)
    return ok({"user": _user(db, user)})


@router.post("/resend-verification", status_code=202, summary="Send a new verification email")
def resend_verification(body: EmailIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                        limiter: RateLimiter = Depends(get_rate_limiter), mailer: EmailSender = Depends(get_mailer)):
    limiter.hit("5/hour", "resend-ip", client_ip(request))
    limiter.hit("3/hour", "resend-email", auth_service.normalize_email(body.email))
    user, token = auth_service.new_verification_token(db, body.email)
    if user and token:
        background.add_task(mailer.send, verification_email(user.email, token, db))
    return ok({"message": _CHECK_EMAIL})


@router.post("/forgot-password", status_code=202, summary="Email a password-reset link")
def forgot_password(body: EmailIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                    limiter: RateLimiter = Depends(get_rate_limiter), mailer: EmailSender = Depends(get_mailer)):
    limiter.hit("5/hour", "forgot-ip", client_ip(request))
    limiter.hit("3/hour", "forgot-email", auth_service.normalize_email(body.email))
    user, token = auth_service.new_password_reset_token(db, body.email)
    if user and token:
        background.add_task(mailer.send, password_reset_email(user.email, token, db))
    return ok({"message": _CHECK_EMAIL})


@router.post("/reset-password", summary="Set a new password with the emailed token; ends all sessions")
def reset_password(body: ResetPasswordIn, request: Request, response: Response, db: Session = Depends(get_db),
                   limiter: RateLimiter = Depends(get_rate_limiter)):
    limiter.hit("10/hour", "reset-ip", client_ip(request))
    auth_service.reset_password(db, body.token, body.new_password)
    clear_session_cookies(response)
    return ok({"message": "Password updated. Please log in with your new password."})
