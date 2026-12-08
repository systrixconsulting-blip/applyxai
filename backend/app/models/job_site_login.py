"""A candidate's login for a job site (LinkedIn, Naukri, ...). The password is stored as ciphertext only."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobSiteLogin(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_site_logins"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    site_key: Mapped[str] = mapped_column(String(48))
    site_name: Mapped[str] = mapped_column(String(80))
    username: Mapped[str] = mapped_column(String(255))
    # Ciphertext. No API ever returns it, and it is not selected into a response.
    password_ciphertext: Mapped[str] = mapped_column(Text)
    # Who typed the login in: the candidate, or the agent who created the account for them.
    added_by: Mapped[str] = mapped_column(String(16), default="candidate", server_default="candidate")
    # untested | connected | failed | blocked (a captcha or code stopped the test). Reset whenever the login changes.
    test_status: Mapped[str] = mapped_column(String(16), default="untested", server_default="untested")
    test_error: Mapped[str] = mapped_column(String(255), default="", server_default="")
    tested_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    __table_args__ = (UniqueConstraint("user_id", "site_key", name="uq_job_site_logins_user_site"),)
