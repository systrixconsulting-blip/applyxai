"""Candidate-visible catalogue — published products with approved prices only."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import User
from backend.app.schemas.monetization import CandidateCatalogueItemOut
from backend.app.services import catalogue_service

router = APIRouter(prefix="/catalogue", tags=["catalogue"])


@router.get("/products")
def list_published_products(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not settings.ENABLE_MONETIZATION_CATALOGUE:
        return ok({"items": [], "enabled": False, "reason": "monetization_catalogue_disabled"})
    items = catalogue_service.list_candidate_catalogue(db)
    return ok({
        "items": [CandidateCatalogueItemOut.model_validate(i).model_dump(mode="json") for i in items],
        "enabled": True,
    })


@router.get("/products/{product_id}/price")
def purchasable_price(product_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services.pricing_service import resolve_published_price
    import uuid

    if not settings.ENABLE_MONETIZATION_CATALOGUE:
        raise AppError("NOT_AVAILABLE", "Catalogue is not enabled.", 404)
    try:
        pid = uuid.UUID(product_id)
    except ValueError:
        raise AppError("NOT_FOUND", "Product not found.", 404)
    price = resolve_published_price(db, product_id=pid)
    if price is None:
        raise AppError("NO_PRICE", "No approved price for checkout.", 409)
    return ok({
        "amount_cents": price.amount_cents,
        "currency": price.currency,
    })
