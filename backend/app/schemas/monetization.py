from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ProductStatusIn = Literal["draft", "active", "archived"]
PriceBookStatusIn = Literal["draft", "active", "archived"]


class ProductCreateIn(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    category: str = ""
    segment: str = "candidate"
    product_type: str = "one_time"
    description: str = ""


class ProductStatusPatchIn(BaseModel):
    status: ProductStatusIn


class ProductOut(BaseModel):
    id: UUID
    sku: str
    name: str
    category: str
    segment: str
    product_type: str
    status: str
    description: str
    created_at: datetime
    model_config = {"from_attributes": True}


class PriceBookCreateIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    currency: str = "INR"
    segment: str = ""


class PriceBookStatusPatchIn(BaseModel):
    status: PriceBookStatusIn


class PriceBookOut(BaseModel):
    id: UUID
    code: str
    name: str
    currency: str
    segment: str
    status: str
    created_at: datetime
    model_config = {"from_attributes": True}


class ProductPriceCreateIn(BaseModel):
    amount_cents: int = Field(ge=0)
    currency: str = "INR"
    price_book_id: UUID | None = None


class ProductPriceOut(BaseModel):
    id: UUID
    product_id: UUID
    price_book_id: UUID
    amount_cents: int
    currency: str
    status: str
    published_at: datetime | None = None
    created_at: datetime
    model_config = {"from_attributes": True}


class CandidateCatalogueItemOut(BaseModel):
    id: UUID
    sku: str
    name: str
    category: str
    segment: str
    product_type: str
    description: str
    price_cents: int
    currency: str


class StaffMeOut(BaseModel):
    workspace: str = "internal_agent"
    role: str
    permissions: list[str]


class StaffMembershipCreateIn(BaseModel):
    user_id: UUID
    role: Literal["internal_agent", "internal_agent_lead", "internal_ops"] = "internal_agent"
    department: str = ""


class StaffAssignmentCreateIn(BaseModel):
    staff_user_id: UUID
    candidate_user_id: UUID
    scope: Literal["support", "placement", "billing_inquiry"] = "support"


class StaffCandidateSummaryOut(BaseModel):
    id: UUID
    email: str
    first_name: str
    last_name: str
    assignment_scope: str
    # Read-only context an assigned agent needs. Never includes credentials, answers, or billing.
    is_active: bool = True
    last_login_at: datetime | None = None
    joined_at: datetime | None = None
    assigned_at: datetime | None = None
    assignment_ends_at: datetime | None = None
    headline: str = ""
    current_title: str = ""
    current_company: str = ""
    experience_years: int | None = None
    skills: list[str] = []
    preferred_roles: list[str] = []
    preferred_locations: list[str] = []
