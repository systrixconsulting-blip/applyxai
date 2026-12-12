import uuid

from pydantic import BaseModel, Field


class SupportMessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    secret: bool = False


class LiveInterviewStartIn(BaseModel):
    """Token is optional: plans include unlimited live interviews, so the API can issue one."""
    token: str = Field(default="", max_length=16)
    application_id: uuid.UUID | None = None


class LiveInterviewApplicationIn(BaseModel):
    application_id: uuid.UUID
