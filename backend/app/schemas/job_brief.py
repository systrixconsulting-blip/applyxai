from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from automation.options import EXPERIENCE_LEVELS, JOB_TYPES, WORK_SETTINGS
from backend.app.services.engine_fields import clean_str_list


def _strict(values: list[str], allowed: list[str], label: str) -> list[str]:
    cleaned = clean_str_list(values, max_items=10, max_len=60, label=label)
    bad = [v for v in cleaned if v not in allowed]
    if bad:
        raise ValueError(f"Invalid {label} {bad}. Allowed: {', '.join(allowed)}")
    return cleaned


class JobBriefIn(BaseModel):
    """The candidate's exact job requirement. Drafts may be partial; submitting checks completeness."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role_titles: list[str] = Field(default_factory=list)
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    work_settings: list[str] = Field(default_factory=list)
    job_types: list[str] = Field(default_factory=list)
    experience_levels: list[str] = Field(default_factory=list)
    industries: list[str] = Field(default_factory=list)
    companies_include: list[str] = Field(default_factory=list)
    companies_exclude: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    experience_min: int | None = Field(default=None, ge=0, le=60)
    experience_max: int | None = Field(default=None, ge=0, le=60)
    salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_max: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_currency: str = Field(default="INR", max_length=8)
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    description: str = Field(default="", max_length=5000)

    @field_validator("role_titles")
    @classmethod
    def _roles(cls, v):
        return clean_str_list(v, max_items=10, max_len=200, label="role title")

    @field_validator("must_have_skills", "nice_to_have_skills")
    @classmethod
    def _skills(cls, v):
        return clean_str_list(v, max_items=30, max_len=80, label="skill")

    @field_validator("locations", "industries", "companies_include", "companies_exclude")
    @classmethod
    def _plain(cls, v):
        return clean_str_list(v, max_items=30, max_len=120, label="entry")

    @field_validator("sources")
    @classmethod
    def _sources(cls, v):
        return [s.lower() for s in clean_str_list(v, max_items=20, max_len=64, label="source")]

    @field_validator("work_settings")
    @classmethod
    def _settings(cls, v):
        return _strict(v, WORK_SETTINGS, "work setting")

    @field_validator("job_types")
    @classmethod
    def _types(cls, v):
        return _strict(v, JOB_TYPES, "job type")

    @field_validator("experience_levels")
    @classmethod
    def _levels(cls, v):
        return _strict(v, EXPERIENCE_LEVELS, "experience level")

    @field_validator("salary_currency")
    @classmethod
    def _currency(cls, v):
        return (v or "INR").upper()

    @model_validator(mode="after")
    def _ranges(self):
        if self.experience_min is not None and self.experience_max is not None and self.experience_min > self.experience_max:
            raise ValueError("Minimum experience cannot be above maximum experience")
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("Minimum salary cannot be above maximum salary")
        return self


class ConfirmQuestionsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leave_unanswered: bool = False


class AutoApplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    enabled: bool
    consent: str = Field(default="", max_length=1000)
    min_score: int = Field(default=75, ge=50, le=100)
    daily_cap: int = Field(default=100, ge=1, le=100)


class BriefReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: str = Field(pattern="^(verify|clarify|pause|resume)$")
    note: str = Field(default="", max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)
