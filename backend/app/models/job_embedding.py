"""Cached embedding vectors for jobs and candidate profiles (learned ranker features)."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobEmbedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_embeddings"
    __table_args__ = (UniqueConstraint("job_id", "model_name", name="uq_job_embeddings_job_model"),)

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    model_name: Mapped[str] = mapped_column(String(120), default="text-embedding-3-small")
    vector: Mapped[list] = mapped_column(JSONType, default=list)
    text_hash: Mapped[str] = mapped_column(String(64), default="", server_default="")
    embedded_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class CandidateEmbedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "candidate_embeddings"
    __table_args__ = (UniqueConstraint("user_id", "model_name", name="uq_candidate_embeddings_user_model"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    model_name: Mapped[str] = mapped_column(String(120), default="text-embedding-3-small")
    vector: Mapped[list] = mapped_column(JSONType, default=list)
    text_hash: Mapped[str] = mapped_column(String(64), default="", server_default="")
    source_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    embedded_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
