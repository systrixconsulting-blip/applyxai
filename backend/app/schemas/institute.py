from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.app.schemas.auth import PASSWORD_MAX, PASSWORD_MIN, _check_password

FrontendTheme = Literal["ocean", "forest", "violet", "sunset", "rose", "ink"]
SiteLayout = Literal["classic", "split", "editorial", "spotlight", "studio"]


class CandidateDetailsIn(BaseModel):
    """Everything is optional. Lengths are enforced again, with messages, in the service."""

    gender: str = Field(default="", max_length=16)
    date_of_birth: str = Field(default="", max_length=10)
    street: str = Field(default="", max_length=255)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    postal_code: str = Field(default="", max_length=16)
    course: str = Field(default="", max_length=120)
    batch: str = Field(default="", max_length=60)
    roll_number: str = Field(default="", max_length=60)
    qualification: str = Field(default="", max_length=120)
    field_of_study: str = Field(default="", max_length=120)
    institution: str = Field(default="", max_length=190)
    passing_year: str = Field(default="", max_length=4)
    guardian_name: str = Field(default="", max_length=190)
    guardian_phone: str = Field(default="", max_length=32)
    fee_category: str = Field(default="", max_length=32)
    # training = campus only; placement = ApplyXAI agents after advance payment.
    enrollment_track: str = Field(default="", max_length=16)


class PlacementPushIn(BaseModel):
    """Upgrade a training-only student to placement (advance payment)."""

    fee_category: str = Field(min_length=1, max_length=32)
    note: str = Field(default="", max_length=500)


class InviteIn(BaseModel):
    """Add a student directly. The email is the login username."""

    name: str = Field(min_length=1, max_length=190)
    phone: str = Field(min_length=5, max_length=32)
    email: EmailStr
    note: str = Field(default="", max_length=500)
    # Set by the institute. Left out, one is generated. Ignored for an account that already exists.
    password: str | None = Field(default=None, min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    details: CandidateDetailsIn = Field(default_factory=CandidateDetailsIn)

    @field_validator("password")
    @classmethod
    def _password_rules(cls, value: str | None) -> str | None:
        return None if value is None else _check_password(value)


class InstituteProfileIn(BaseModel):
    name: str | None = Field(default=None, max_length=190)
    contact_name: str | None = Field(default=None, max_length=190)
    phone: str | None = Field(default=None, max_length=32)
    institute_type: str | None = Field(default=None, max_length=32)
    gstin: str | None = Field(default=None, max_length=15)
    pan_number: str | None = Field(default=None, max_length=10)


class InstituteSettingsIn(BaseModel):
    timezone: str | None = None
    notify_invites: bool | None = None
    notify_acceptances: bool | None = None
    notify_low_seats: bool | None = None
    low_seat_threshold: int | None = Field(default=None, ge=1, le=50)
    invite_expiry_days: int | None = Field(default=None, ge=1, le=30)
    invite_note: str | None = Field(default=None, max_length=500)
    custom_domain: str | None = Field(default=None, max_length=253)
    custom_subdomain: str | None = Field(default=None, max_length=253)
    frontend_theme: FrontendTheme | None = None
    frontend_accent: str | None = Field(default=None, max_length=7)
    site_layout: SiteLayout | None = None
    white_label_enabled: bool | None = None
    brand_name: str | None = Field(default=None, max_length=80)
    logo_url: str | None = Field(default=None, max_length=512)
    favicon_url: str | None = Field(default=None, max_length=512)
    hide_platform_name: bool | None = None
    support_email: str | None = Field(default=None, max_length=320)
    site_seo_title: str | None = Field(default=None, max_length=200)
    site_headline: str | None = Field(default=None, max_length=400)
    site_tagline: str | None = Field(default=None, max_length=1000)
    site_banner_url: str | None = Field(default=None, max_length=512)
    site_cta_label: str | None = Field(default=None, max_length=200)
    site_cta_url: str | None = Field(default=None, max_length=512)
    site_highlights_title: str | None = Field(default=None, max_length=80)
    site_highlight_1_title: str | None = Field(default=None, max_length=60)
    site_highlight_1_body: str | None = Field(default=None, max_length=180)
    site_highlight_2_title: str | None = Field(default=None, max_length=60)
    site_highlight_2_body: str | None = Field(default=None, max_length=180)
    site_highlight_3_title: str | None = Field(default=None, max_length=60)
    site_highlight_3_body: str | None = Field(default=None, max_length=180)
    site_advantages_title: str | None = Field(default=None, max_length=80)
    site_advantages_body: str | None = Field(default=None, max_length=400)
    site_advantage_1_title: str | None = Field(default=None, max_length=60)
    site_advantage_1_body: str | None = Field(default=None, max_length=180)
    site_advantage_1_image: str | None = Field(default=None, max_length=512)
    site_advantage_2_title: str | None = Field(default=None, max_length=60)
    site_advantage_2_body: str | None = Field(default=None, max_length=180)
    site_advantage_2_image: str | None = Field(default=None, max_length=512)
    site_advantage_3_title: str | None = Field(default=None, max_length=60)
    site_advantage_3_body: str | None = Field(default=None, max_length=180)
    site_advantage_3_image: str | None = Field(default=None, max_length=512)
    site_placements_title: str | None = Field(default=None, max_length=80)
    site_placements_intro: str | None = Field(default=None, max_length=400)
    site_placements: list[dict] | None = None
    site_placement_1_role: str | None = Field(default=None, max_length=60)
    site_placement_1_company: str | None = Field(default=None, max_length=80)
    site_placement_1_student: str | None = Field(default=None, max_length=60)
    site_placement_1_year: str | None = Field(default=None, max_length=20)
    site_placement_2_role: str | None = Field(default=None, max_length=60)
    site_placement_2_company: str | None = Field(default=None, max_length=80)
    site_placement_2_student: str | None = Field(default=None, max_length=60)
    site_placement_2_year: str | None = Field(default=None, max_length=20)
    site_placement_3_role: str | None = Field(default=None, max_length=60)
    site_placement_3_company: str | None = Field(default=None, max_length=80)
    site_placement_3_student: str | None = Field(default=None, max_length=60)
    site_placement_3_year: str | None = Field(default=None, max_length=20)
    site_reviews_title: str | None = Field(default=None, max_length=80)
    site_reviews_intro: str | None = Field(default=None, max_length=400)
    site_reviews: list[dict] | None = None
    site_review_1_quote: str | None = Field(default=None, max_length=180)
    site_review_1_name: str | None = Field(default=None, max_length=60)
    site_review_1_detail: str | None = Field(default=None, max_length=80)
    site_review_2_quote: str | None = Field(default=None, max_length=180)
    site_review_2_name: str | None = Field(default=None, max_length=60)
    site_review_2_detail: str | None = Field(default=None, max_length=80)
    site_review_3_quote: str | None = Field(default=None, max_length=180)
    site_review_3_name: str | None = Field(default=None, max_length=60)
    site_review_3_detail: str | None = Field(default=None, max_length=80)
    site_steps_title: str | None = Field(default=None, max_length=80)
    site_step_1: str | None = Field(default=None, max_length=180)
    site_step_2: str | None = Field(default=None, max_length=180)
    site_step_3: str | None = Field(default=None, max_length=180)
    site_contact_title: str | None = Field(default=None, max_length=80)
    site_contact_note: str | None = Field(default=None, max_length=400)
    site_contact_email: str | None = Field(default=None, max_length=320)
    site_contact_phone: str | None = Field(default=None, max_length=40)
    site_contact_address: str | None = Field(default=None, max_length=240)
    site_contact_hours: str | None = Field(default=None, max_length=120)
    site_contact_cta_label: str | None = Field(default=None, max_length=40)
    site_contact_map_url: str | None = Field(default=None, max_length=512)
    site_copyright: str | None = Field(default=None, max_length=160)
    site_courses_title: str | None = Field(default=None, max_length=80)
    site_courses_intro: str | None = Field(default=None, max_length=400)
    site_gallery_title: str | None = Field(default=None, max_length=80)
    site_gallery_intro: str | None = Field(default=None, max_length=400)
    site_gallery_item_ids: list[str] | None = None
    site_sections_enabled: dict[str, bool] | None = None
    site_section_layouts: dict[str, str] | None = None
    site_section_home_counts: dict[str, int] | None = None
    site_features_title: str | None = Field(default=None, max_length=80)
    site_features_eyebrow: str | None = Field(default=None, max_length=40)
    site_features_body: str | None = Field(default=None, max_length=400)
    site_features: list[dict] | None = None
    site_how_title: str | None = Field(default=None, max_length=80)
    site_how_eyebrow: str | None = Field(default=None, max_length=40)
    site_how_body: str | None = Field(default=None, max_length=400)
    site_how_steps: list[dict] | None = None
    site_interview_title: str | None = Field(default=None, max_length=80)
    site_interview_eyebrow: str | None = Field(default=None, max_length=40)
    site_interview_body: str | None = Field(default=None, max_length=400)
    site_interview_image: str | None = Field(default=None, max_length=512)
    site_interview_visual_label: str | None = Field(default=None, max_length=60)
    site_interview_mock_title: str | None = Field(default=None, max_length=80)
    site_interview_mock_body: str | None = Field(default=None, max_length=240)
    site_interview_mock_points: list[str] | None = None
    site_interview_live_title: str | None = Field(default=None, max_length=80)
    site_interview_live_body: str | None = Field(default=None, max_length=240)
    site_interview_live_points: list[str] | None = None
    site_interview_highlights: list[dict] | None = None
    site_about_title: str | None = Field(default=None, max_length=80)
    site_about_eyebrow: str | None = Field(default=None, max_length=40)
    site_about_body: str | None = Field(default=None, max_length=6000)
    site_about_mission: str | None = Field(default=None, max_length=900)
    site_about_vision: str | None = Field(default=None, max_length=900)
    site_about_image: str | None = Field(default=None, max_length=512)
    site_about_highlights_title: str | None = Field(default=None, max_length=80)
    site_about_highlights: list[dict] | None = None
    site_about_stats: list[dict] | None = None
    site_about_story_title: str | None = Field(default=None, max_length=80)
    site_about_story_body: str | None = Field(default=None, max_length=4000)
    site_about_story_image: str | None = Field(default=None, max_length=512)
    site_about_cta_label: str | None = Field(default=None, max_length=40)
    site_about_cta_url: str | None = Field(default=None, max_length=200)
    site_about_cta_body: str | None = Field(default=None, max_length=240)
    site_topbar_enabled: bool | None = None
    site_topbar_note: str | None = Field(default=None, max_length=160)
    site_topbar_show_phone: bool | None = None
    site_topbar_show_email: bool | None = None
    site_topbar_show_hours: bool | None = None
    site_topbar_show_social: bool | None = None
    site_social_links: dict | None = None
    site_menu: list[dict] | None = None
    smtp_enabled: bool | None = None
    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_username: str | None = Field(default=None, max_length=320)
    smtp_from_address: str | None = Field(default=None, max_length=320)
    smtp_password: str | None = Field(default=None, max_length=200)


class TestEmailIn(BaseModel):
    to: EmailStr | None = None


class InstituteContextIn(BaseModel):
    institute_id: str = Field(min_length=36, max_length=36)


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class StatusIn(BaseModel):
    status: str = Field(min_length=3, max_length=32)


class PasswordIn(BaseModel):
    password: str = Field(min_length=10, max_length=128)


class CampusContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(default="", max_length=40)
    subject: str = Field(default="", max_length=160)
    message: str = Field(min_length=10, max_length=4000)


class ContactRequestStatusIn(BaseModel):
    status: Literal["new", "read", "archived"]
