"""Admin price book and draft/approve/publish workflow — no invented active prices."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import PriceBook, PriceBookStatus, Product, ProductPrice, ProductPriceStatus, User
from backend.app.services import admin_service
from backend.app.services.catalogue_service import ensure_default_price_book


def list_price_books(db: Session) -> list[PriceBook]:
    return list(db.scalars(select(PriceBook).order_by(PriceBook.code)))


def create_price_book(
    db: Session,
    admin: User,
    *,
    code: str,
    name: str,
    currency: str = "INR",
    segment: str = "",
) -> PriceBook:
    code = code.strip().lower()
    if db.scalar(select(PriceBook).where(PriceBook.code == code)):
        raise AppError("CONFLICT", "Price book code already exists.", 409)
    book = PriceBook(code=code, name=name.strip(), currency=currency.upper(), segment=segment, status=PriceBookStatus.DRAFT)
    db.add(book)
    db.flush()
    admin_service._audit(db, admin, "catalogue.price_book.create", target_label=code)
    return book


def set_price_book_status(db: Session, admin: User, book: PriceBook, status: PriceBookStatus) -> PriceBook:
    book.status = status
    admin_service._audit(db, admin, "catalogue.price_book.status", target_label=book.code, status=status.value)
    return book


def create_draft_price(
    db: Session,
    admin: User,
    product: Product,
    *,
    amount_cents: int,
    currency: str,
    price_book_id: uuid.UUID | None = None,
) -> ProductPrice:
    if amount_cents < 0:
        raise AppError("VALIDATION", "amount_cents must be non-negative.", 422)
    book = db.get(PriceBook, price_book_id) if price_book_id else ensure_default_price_book(db)
    if book is None:
        raise AppError("NOT_FOUND", "Price book not found.", 404)
    row = ProductPrice(
        product_id=product.id,
        price_book_id=book.id,
        amount_cents=amount_cents,
        currency=currency.upper(),
        status=ProductPriceStatus.DRAFT,
    )
    db.add(row)
    db.flush()
    admin_service._audit(
        db, admin, "catalogue.price.draft", target_label=product.sku,
        amount_cents=amount_cents, currency=currency, price_book=book.code,
    )
    return row


def approve_price(db: Session, admin: User, price: ProductPrice) -> ProductPrice:
    if price.status != ProductPriceStatus.DRAFT:
        raise AppError("VALIDATION", "Only draft prices can be approved.", 422)
    price.status = ProductPriceStatus.APPROVED
    admin_service._audit(db, admin, "catalogue.price.approve", target_label=str(price.id))
    return price


def publish_price(db: Session, admin: User, price: ProductPrice) -> ProductPrice:
    if price.status != ProductPriceStatus.APPROVED:
        raise AppError("VALIDATION", "Only approved prices can be published.", 422)
    book = db.get(PriceBook, price.price_book_id)
    if book is None or book.status != PriceBookStatus.ACTIVE:
        raise AppError("VALIDATION", "Price book must be active before publishing.", 422)
    price.status = ProductPriceStatus.PUBLISHED
    price.published_at = datetime.now(timezone.utc)
    price.published_by_user_id = admin.id
    admin_service._audit(db, admin, "catalogue.price.publish", target_label=str(price.id))
    return price


def list_product_prices(db: Session, product_id: uuid.UUID) -> list[ProductPrice]:
    return list(
        db.scalars(select(ProductPrice).where(ProductPrice.product_id == product_id).order_by(ProductPrice.created_at.desc()))
    )
