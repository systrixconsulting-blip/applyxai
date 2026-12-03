"""Super Admin domain request bodies."""

from pydantic import BaseModel, Field

from backend.app.models.enums import DomainType


class DomainCreateIn(BaseModel):
    hostname: str = Field(min_length=1, max_length=253)
    domain_type: DomainType | None = None


class DomainReasonIn(BaseModel):
    reason: str = Field(default="", max_length=500)


class DomainReleaseIn(BaseModel):
    reason: str = Field(default="", max_length=500)
    waive: bool = False
