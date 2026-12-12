"""Candidate self-service: availability (Away mode) and Career Connect device registration."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.services import availability_service, mobile_push_service

router = APIRouter(prefix="/me", tags=["me"])


class AvailabilityIn(BaseModel):
    away: bool


class DeviceIn(BaseModel):
    fcm_token: str = Field(min_length=20, max_length=512)
    platform: str = Field(default="android", max_length=32)


class DeviceOutIn(BaseModel):
    fcm_token: str = Field(min_length=20, max_length=512)


@router.get("/availability", summary="Away / Available status")
def get_availability(user: User = Depends(get_current_user)):
    return ok(availability_service.availability_out(user))


@router.patch("/availability", summary="Set Away or Available (pauses / resumes automation)")
def patch_availability(
    body: AvailabilityIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("30/hour", "availability", str(user.id))
    result = availability_service.set_away(db, user, body.away)
    db.commit()
    return ok(result)


@router.post("/devices", summary="Register a Career Connect FCM device token")
def register_device(
    body: DeviceIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("60/hour", "device-register", str(user.id))
    result = mobile_push_service.register_device(db, user, fcm_token=body.fcm_token, platform=body.platform)
    db.commit()
    return ok(result)


@router.delete("/devices", summary="Unregister a Career Connect FCM device token")
def unregister_device(
    body: DeviceOutIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mobile_push_service.unregister_device(db, user, body.fcm_token)
    db.commit()
    return ok({"message": "Device removed."})
