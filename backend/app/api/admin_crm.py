"""Admin OD-18 staged CRM identity map — propose / confirm / rollback (no blind merge)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models.user import User
from backend.app.services import admin_service, crm_identity_map_service

router = APIRouter(
    prefix="/admin/crm",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class ProposeLinkIn(BaseModel):
    left_entity_type: str = Field(min_length=2, max_length=64)
    left_entity_id: str = Field(min_length=1, max_length=64)
    right_entity_type: str = Field(min_length=2, max_length=64)
    right_entity_id: str = Field(min_length=1, max_length=64)
    notes: str = ""
    policy_version: str = crm_identity_map_service.DEFAULT_POLICY_VERSION


@router.get("/links", summary="List staged CRM entity links")
def list_links(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return ok({"items": crm_identity_map_service.list_links(db, status=status, limit=limit)})


@router.post("/links", summary="Propose a staged identity link (no merge)")
def propose_link(body: ProposeLinkIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = crm_identity_map_service.propose_link(
        db,
        actor=admin,
        left_entity_type=body.left_entity_type,
        left_entity_id=body.left_entity_id,
        right_entity_type=body.right_entity_type,
        right_entity_id=body.right_entity_id,
        notes=body.notes,
        policy_version=body.policy_version,
    )
    admin_service._audit(db, admin, "crm.link.propose", None, target_label=str(row.id))
    db.commit()
    return ok(crm_identity_map_service.link_out(row))


@router.post("/links/{link_id}/confirm", summary="Confirm staged link (does not rewrite silo rows)")
def confirm_link(
    link_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    expected_policy_version: str | None = Query(default=None),
):
    row = crm_identity_map_service.confirm_link(
        db, link_id, actor=admin, expected_policy_version=expected_policy_version
    )
    admin_service._audit(db, admin, "crm.link.confirm", None, target_label=str(row.id))
    db.commit()
    return ok(crm_identity_map_service.link_out(row))


@router.post("/links/{link_id}/rollback", summary="Rollback proposed or confirmed link")
def rollback_link(link_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = crm_identity_map_service.rollback_link(db, link_id, actor=admin)
    admin_service._audit(db, admin, "crm.link.rollback", None, target_label=str(row.id))
    db.commit()
    return ok(crm_identity_map_service.link_out(row))
