"""MP-S5: candidate-owned cover letter document artifacts."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0079"
down_revision: Union[str, None] = "0078"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_cover_letter_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("quality_review_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=255), server_default="", nullable=False),
        sa.Column("company", sa.String(length=255), server_default="", nullable=False),
        sa.Column("job_title", sa.String(length=255), server_default="", nullable=False),
        sa.Column("body", sa.Text(), server_default="", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column("artifact_hash", sa.String(length=64), server_default="", nullable=False),
        sa.Column("resume_ref", sa.String(length=255), server_default="", nullable=False),
        sa.Column("provenance", sa.String(length=64), server_default="cover_letter_specialist", nullable=False),
        sa.Column("content_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("fabricated", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quality_review_id"], ["ai_quality_reviews.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_cover_letter_documents_candidate_user_id", "ai_cover_letter_documents", ["candidate_user_id"])
    op.create_index("ix_ai_cover_letter_documents_job_id", "ai_cover_letter_documents", ["job_id"])
    op.create_index("ix_ai_cover_letter_documents_workflow_id", "ai_cover_letter_documents", ["workflow_id"])
    op.create_index("ix_ai_cover_letter_documents_quality_review_id", "ai_cover_letter_documents", ["quality_review_id"])
    op.create_index("ix_ai_cover_letter_documents_status", "ai_cover_letter_documents", ["status"])
    op.create_index("ix_ai_cover_letter_documents_artifact_hash", "ai_cover_letter_documents", ["artifact_hash"])


def downgrade() -> None:
    op.drop_index("ix_ai_cover_letter_documents_artifact_hash", table_name="ai_cover_letter_documents")
    op.drop_index("ix_ai_cover_letter_documents_status", table_name="ai_cover_letter_documents")
    op.drop_index("ix_ai_cover_letter_documents_quality_review_id", table_name="ai_cover_letter_documents")
    op.drop_index("ix_ai_cover_letter_documents_workflow_id", table_name="ai_cover_letter_documents")
    op.drop_index("ix_ai_cover_letter_documents_job_id", table_name="ai_cover_letter_documents")
    op.drop_index("ix_ai_cover_letter_documents_candidate_user_id", table_name="ai_cover_letter_documents")
    op.drop_table("ai_cover_letter_documents")
