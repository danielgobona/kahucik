"""quiz shares

Revision ID: 002_quiz_shares
Revises: 001_initial
Create Date: 2026-12-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_quiz_shares"
down_revision: Union[str, Sequence[str], None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quiz_shares",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "quiz_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("quizzes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_quiz_shares_quiz_id", "quiz_shares", ["quiz_id"])
    op.create_index("ix_quiz_shares_user_id", "quiz_shares", ["user_id"])
    op.create_unique_constraint("uq_quiz_share_user", "quiz_shares", ["quiz_id", "user_id"])


def downgrade() -> None:
    op.drop_constraint("uq_quiz_share_user", "quiz_shares", type_="unique")
    op.drop_index("ix_quiz_shares_user_id", table_name="quiz_shares")
    op.drop_index("ix_quiz_shares_quiz_id", table_name="quiz_shares")
    op.drop_table("quiz_shares")
