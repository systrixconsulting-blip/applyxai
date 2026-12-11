"""Candidate-facing interview schedules and offers (read-only)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import pipeline_service

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


@router.get("/interviews", summary="Your interview schedules")
def list_my_interviews(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": pipeline_service.my_interviews(db, user.id)})


@router.get("/offers", summary="Your job offers")
def list_my_offers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": pipeline_service.my_offers(db, user.id)})
