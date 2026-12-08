from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

InterviewStatus = Literal["scheduled", "completed", "cancelled", "no_show"]
InterviewMode = Literal["phone", "video", "onsite", "assessment"]
OfferStatus = Literal["offered", "negotiating", "accepted", "declined", "withdrawn"]


class InterviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    application_id: str | None = None
    job_title: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=255)
    round_name: str = Field(default="", max_length=120)
    mode: InterviewMode = "video"
    status: InterviewStatus = "scheduled"
    scheduled_at: datetime | None = None
    interviewer: str = Field(default="", max_length=255)
    location_or_link: str = Field(default="", max_length=1024)
    notes: str = Field(default="", max_length=4000)


class OfferIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    application_id: str | None = None
    job_title: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=255)
    status: OfferStatus = "offered"
    compensation: str = Field(default="", max_length=160)
    offered_on: date | None = None
    joining_on: date | None = None
    notes: str = Field(default="", max_length=4000)
