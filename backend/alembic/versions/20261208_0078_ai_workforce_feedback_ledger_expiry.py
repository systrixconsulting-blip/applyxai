"""MP-S5: candidate feedback + shared ledger claim expiry."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0078"
down_revision: Union[str, None] = "0077"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ai_shared_execution_ledger", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_ai_shared_execution_ledger_expires_at", "ai_shared_execution_ledger", ["expires_at"])

    op.create_table(
        "ai_candidate_feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("feedback_kind", sa.String(length=64), server_default="", nullable=False),
        sa.Column("rating", sa.Integer(), server_default="0", nullable=False),
        sa.Column("comment", sa.Text(), server_default="", nullable=False),
        sa.Column("target_ref", sa.String(length=255), server_default="", nullable=False),
        sa.Column("provenance", sa.String(length=64), server_default="candidate", nullable=False),
        sa.Column("evidence_class", sa.String(length=32), server_default="preference", nullable=False),
        sa.Column("payload_json", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_candidate_feedback_candidate_user_id", "ai_candidate_feedback", ["candidate_user_id"])
    op.create_index("ix_ai_candidate_feedback_workflow_id", "ai_candidate_feedback", ["workflow_id"])
    op.create_index("ix_ai_candidate_feedback_task_id", "ai_candidate_feedback", ["task_id"])
    op.create_index("ix_ai_candidate_feedback_feedback_kind", "ai_candidate_feedback", ["feedback_kind"])


def downgrade() -> None:
    op.drop_index("ix_ai_candidate_feedback_feedback_kind", table_name="ai_candidate_feedback")
    op.drop_index("ix_ai_candidate_feedback_task_id", table_name="ai_candidate_feedback")
    op.drop_index("ix_ai_candidate_feedback_workflow_id", table_name="ai_candidate_feedback")
    op.drop_index("ix_ai_candidate_feedback_candidate_user_id", table_name="ai_candidate_feedback")
    op.drop_table("ai_candidate_feedback")
    op.drop_index("ix_ai_shared_execution_ledger_expires_at", table_name="ai_shared_execution_ledger")
    op.drop_column("ai_shared_execution_ledger", "expires_at")
