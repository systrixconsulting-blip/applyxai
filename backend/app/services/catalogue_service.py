"""Product catalogue lifecycle — DRAFT until explicitly activated."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import Product, ProductStatus, ProductVersion, User
from backend.app.models.enums import PriceBookStatus
from backend.app.models.monetization import PriceBook
from backend.app.services import admin_service
from backend.app.services.pricing_service import resolve_published_price


def create_product_draft(
    db: Session,
    admin: User,
    *,
    sku: str,
    name: str,
    category: str = "",
    segment: str = "candidate",
    product_type: str = "one_time",
    description: str = "",
) -> Product:
    sku = sku.strip().upper()
    if not sku:
        raise AppError("VALIDATION", "SKU is required.", 422)
    if db.scalar(select(Product).where(Product.sku == sku)):
        raise AppError("CONFLICT", "SKU already exists.", 409)
    product = Product(
        sku=sku,
        name=name.strip(),
        category=category,
        segment=segment,
        product_type=product_type,
        status=ProductStatus.DRAFT,
        description=description,
    )
    db.add(product)
    db.flush()
    version = ProductVersion(product_id=product.id, version_number=1, status=ProductStatus.DRAFT)
    db.add(version)
    admin_service._audit(db, admin, "catalogue.product.create", target_label=sku, sku=sku, status="draft")
    return product


def set_product_status(db: Session, admin: User, product: Product, status: ProductStatus) -> Product:
    if status == ProductStatus.ACTIVE:
        # Customer visibility still requires published price + governance gates in API layer.
        pass
    product.status = status
    admin_service._audit(db, admin, "catalogue.product.status", target_label=product.sku, status=status.value)
    return product


def list_candidate_catalogue(db: Session) -> list[dict]:
    """Only ACTIVE products with a published effective price."""
    products = db.scalars(select(Product).where(Product.status == ProductStatus.ACTIVE).order_by(Product.sku)).all()
    out: list[dict] = []
    for p in products:
        price = resolve_published_price(db, product_id=p.id)
        if price is None:
            continue
        out.append({
            "id": str(p.id),
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "segment": p.segment,
            "product_type": p.product_type,
            "description": p.description,
            "price_cents": price.amount_cents,
            "currency": price.currency,
        })
    return out


def ensure_default_price_book(db: Session) -> PriceBook:
    book = db.scalar(select(PriceBook).where(PriceBook.code == "default"))
    if book is None:
        book = PriceBook(code="default", name="Default", currency="INR", status=PriceBookStatus.DRAFT)
        db.add(book)
        db.flush()
    return book


def list_admin_products(db: Session) -> list[Product]:
    return list(db.scalars(select(Product).order_by(Product.sku)))
