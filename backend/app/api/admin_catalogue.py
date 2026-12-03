"""Super Admin product catalogue, price books and publish governance."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import PriceBook, PriceBookStatus, Product, ProductPrice, ProductStatus, User
from backend.app.schemas.monetization import (
    PriceBookCreateIn,
    PriceBookOut,
    PriceBookStatusPatchIn,
    ProductCreateIn,
    ProductOut,
    ProductPriceCreateIn,
    ProductPriceOut,
    ProductStatusPatchIn,
)
from backend.app.services import catalogue_service, pricing_admin_service

router = APIRouter(prefix="/admin/catalogue", tags=["admin"], dependencies=[Depends(require_platform_host), Depends(require_admin)])


@router.get("/products")
def list_products(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    items = catalogue_service.list_admin_products(db)
    return ok({"items": [ProductOut.model_validate(p).model_dump(mode="json") for p in items]})


@router.post("/products")
def create_product(body: ProductCreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    product = catalogue_service.create_product_draft(
        db, admin, sku=body.sku, name=body.name, category=body.category,
        segment=body.segment, product_type=body.product_type, description=body.description,
    )
    db.commit()
    return ok(ProductOut.model_validate(product).model_dump(mode="json"))


@router.patch("/products/{product_id}/status")
def patch_product_status(
    product_id: uuid.UUID, body: ProductStatusPatchIn,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise AppError("NOT_FOUND", "Product not found.", 404)
    catalogue_service.set_product_status(db, admin, product, ProductStatus(body.status))
    db.commit()
    return ok(ProductOut.model_validate(product).model_dump(mode="json"))


@router.get("/price-books")
def list_price_books(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    books = pricing_admin_service.list_price_books(db)
    return ok({"items": [PriceBookOut.model_validate(b).model_dump(mode="json") for b in books]})


@router.post("/price-books")
def create_price_book(body: PriceBookCreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    book = pricing_admin_service.create_price_book(
        db, admin, code=body.code, name=body.name, currency=body.currency, segment=body.segment,
    )
    db.commit()
    return ok(PriceBookOut.model_validate(book).model_dump(mode="json"))


@router.patch("/price-books/{book_id}/status")
def patch_price_book_status(
    book_id: uuid.UUID, body: PriceBookStatusPatchIn,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    book = db.get(PriceBook, book_id)
    if book is None:
        raise AppError("NOT_FOUND", "Price book not found.", 404)
    pricing_admin_service.set_price_book_status(db, admin, book, PriceBookStatus(body.status))
    db.commit()
    return ok(PriceBookOut.model_validate(book).model_dump(mode="json"))


@router.get("/products/{product_id}/prices")
def list_prices(product_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.get(Product, product_id) is None:
        raise AppError("NOT_FOUND", "Product not found.", 404)
    prices = pricing_admin_service.list_product_prices(db, product_id)
    return ok({"items": [ProductPriceOut.model_validate(p).model_dump(mode="json") for p in prices]})


@router.post("/products/{product_id}/prices")
def create_price(
    product_id: uuid.UUID, body: ProductPriceCreateIn,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise AppError("NOT_FOUND", "Product not found.", 404)
    row = pricing_admin_service.create_draft_price(
        db, admin, product,
        amount_cents=body.amount_cents, currency=body.currency, price_book_id=body.price_book_id,
    )
    db.commit()
    return ok(ProductPriceOut.model_validate(row).model_dump(mode="json"))


@router.post("/prices/{price_id}/approve")
def approve_price(price_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    price = db.get(ProductPrice, price_id)
    if price is None:
        raise AppError("NOT_FOUND", "Price not found.", 404)
    pricing_admin_service.approve_price(db, admin, price)
    db.commit()
    return ok(ProductPriceOut.model_validate(price).model_dump(mode="json"))


@router.post("/prices/{price_id}/publish")
def publish_price(price_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    price = db.get(ProductPrice, price_id)
    if price is None:
        raise AppError("NOT_FOUND", "Price not found.", 404)
    pricing_admin_service.publish_price(db, admin, price)
    db.commit()
    return ok(ProductPriceOut.model_validate(price).model_dump(mode="json"))
