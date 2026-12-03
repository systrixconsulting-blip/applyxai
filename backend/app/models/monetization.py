"""Monetization catalogue, pricing, entitlements and internal staff membership."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin, str_enum
from backend.app.models.enums import (
    EntitlementStatus,
    PriceBookStatus,
    ProductPriceStatus,
    ProductStatus,
    StaffAssignmentScope,
    StaffAssignmentStatus,
    StaffMemberRole,
    StaffMemberStatus,
)


class Product(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "products"

    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(64), default="", index=True)
    segment: Mapped[str] = mapped_column(String(32), default="candidate", index=True)
    product_type: Mapped[str] = mapped_column(String(32), default="one_time")
    status: Mapped[ProductStatus] = mapped_column(
        str_enum(ProductStatus, "product_status"), default=ProductStatus.DRAFT, index=True
    )
    description: Mapped[str] = mapped_column(Text, default="")
    fulfilment_type: Mapped[str] = mapped_column(String(32), default="")
    tax_category_ref: Mapped[str] = mapped_column(String(64), default="")
    feature_entitlements: Mapped[dict] = mapped_column(JSONType, default=dict)

    versions: Mapped[list["ProductVersion"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class ProductVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "product_versions"
    __table_args__ = (UniqueConstraint("product_id", "version_number", name="uq_product_versions_product_version"),)

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[ProductStatus] = mapped_column(
        str_enum(ProductStatus, "product_version_status"), default=ProductStatus.DRAFT
    )
    effective_from: Mapped[datetime | None] = mapped_column(UTCDateTime())
    effective_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    changelog: Mapped[str] = mapped_column(Text, default="")

    product: Mapped[Product] = relationship(back_populates="versions")


class PriceBook(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "price_books"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    segment: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[PriceBookStatus] = mapped_column(
        str_enum(PriceBookStatus, "price_book_status"), default=PriceBookStatus.DRAFT, index=True
    )


class ProductPrice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "product_prices"

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    product_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("product_versions.id", ondelete="SET NULL"), index=True
    )
    price_book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("price_books.id", ondelete="RESTRICT"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[ProductPriceStatus] = mapped_column(
        str_enum(ProductPriceStatus, "product_price_status"), default=ProductPriceStatus.DRAFT, index=True
    )
    effective_from: Mapped[datetime | None] = mapped_column(UTCDateTime())
    effective_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    published_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PlanSkuMapping(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Legacy bridge — rows populated only after OD-04 approval."""

    __tablename__ = "plan_sku_mappings"

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), unique=True, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)
    notes: Mapped[str] = mapped_column(Text, default="")


class Entitlement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "entitlements"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), index=True)
    sku: Mapped[str] = mapped_column(String(64), default="", index=True)
    status: Mapped[EntitlementStatus] = mapped_column(
        str_enum(EntitlementStatus, "entitlement_status"), default=EntitlementStatus.PENDING, index=True
    )
    source_type: Mapped[str] = mapped_column(String(32), default="")
    source_id: Mapped[str] = mapped_column(String(64), default="")
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    limits: Mapped[dict] = mapped_column(JSONType, default=dict)


class StaffMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_members"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    role: Mapped[StaffMemberRole] = mapped_column(
        str_enum(StaffMemberRole, "staff_member_role"), default=StaffMemberRole.INTERNAL_AGENT
    )
    status: Mapped[StaffMemberStatus] = mapped_column(
        str_enum(StaffMemberStatus, "staff_member_status"), default=StaffMemberStatus.ACTIVE, index=True
    )
    department: Mapped[str] = mapped_column(String(64), default="")
    permissions: Mapped[dict] = mapped_column(JSONType, default=dict)


class StaffCandidateAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_candidate_assignments"

    staff_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scope: Mapped[StaffAssignmentScope] = mapped_column(
        str_enum(StaffAssignmentScope, "staff_assignment_scope"), default=StaffAssignmentScope.SUPPORT
    )
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    valid_from: Mapped[datetime | None] = mapped_column(UTCDateTime())
    valid_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[StaffAssignmentStatus] = mapped_column(
        str_enum(StaffAssignmentStatus, "staff_assignment_status"),
        default=StaffAssignmentStatus.ACTIVE,
        index=True,
    )
