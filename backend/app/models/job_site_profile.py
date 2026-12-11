"""Job-site account completeness: Master Profile → board profile fill tracking."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobSiteProfileCompletion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_site_profile_completions"

    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    site_key: Mapped[str] = mapped_column(String(48), index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending")
    # pending | running | completed | paused | failed | needs_agent
    percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    missing_sections: Mapped[list] = mapped_column(JSONType, default=list, server_default="[]")
    filled_sections: Mapped[list] = mapped_column(JSONType, default=list, server_default="[]")
    last_run_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error: Mapped[str] = mapped_column(String(500), default="", server_default="")
    evidence: Mapped[dict] = mapped_column(JSONType, default=dict, server_default="{}")
    intervention_type: Mapped[str] = mapped_column(String(32), default="", server_default="")

    __table_args__ = (UniqueConstraint("candidate_id", "site_key", name="uq_job_site_profile_completions_candidate_site"),)
