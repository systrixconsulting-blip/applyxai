"""Price book resolution — refuses unapproved or unpublished prices."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import PriceBook, PriceBookStatus, ProductPrice, ProductPriceStatus


def _now() -> datetime:
    return datetime.now(timezone.utc)


def resolve_published_price(
    db: Session,
    *,
    product_id,
    price_book_code: str = "default",
    at: datetime | None = None,
) -> ProductPrice | None:
    """Return a published price row effective at `at`, or None if checkout must be blocked."""
    at = at or _now()
    book = db.scalar(
        select(PriceBook).where(
            PriceBook.code == price_book_code,
            PriceBook.status == PriceBookStatus.ACTIVE,
        )
    )
    if book is None:
        return None
    price = db.scalar(
        select(ProductPrice)
        .where(
            ProductPrice.product_id == product_id,
            ProductPrice.price_book_id == book.id,
            ProductPrice.status == ProductPriceStatus.PUBLISHED,
        )
        .order_by(ProductPrice.published_at.desc())
    )
    if price is None:
        return None
    if price.effective_from is not None and price.effective_from > at:
        return None
    if price.effective_until is not None and price.effective_until < at:
        return None
    if price.amount_cents < 0:
        return None
    return price
