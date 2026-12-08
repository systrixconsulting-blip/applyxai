"""Candidate-facing MP-S5 workforce registry routes (gated; no fabricated activity)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import ai_workforce_registry as registry

router = APIRouter(prefix="/ai", tags=["ai-workforce"])


@router.get("/workers", summary="List the eleven logical AI workforce workers")
def list_workers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    items = registry.list_workers(db)
    return ok({"items": items, "count": len(items), "flags": registry.workforce_flag_snapshot()})


@router.get("/workforce", summary="Candidate workforce overview (registry + flags; no fake activity)")
def workforce_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    items = registry.list_workers(db)
    return ok(
        {
            "candidate_user_id": str(user.id),
            "workers": items,
            "workflows": [],
            "tasks": [],
            "flags": registry.workforce_flag_snapshot(),
        }
    )
