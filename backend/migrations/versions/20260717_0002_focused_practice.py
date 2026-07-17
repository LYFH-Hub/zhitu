"""Add focused practice metadata to interview sessions."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260717_0002"
down_revision: str | Sequence[str] | None = "20260716_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column("source_session_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("mode", sa.String(20), server_default="STANDARD", nullable=False),
    )
    op.add_column(
        "interview_sessions",
        sa.Column(
            "practice_focus",
            postgresql.JSONB(),
            server_default="[]",
            nullable=False,
        ),
    )
    op.create_foreign_key(
        "fk_interview_sessions_source_session_id_interview_sessions",
        "interview_sessions",
        "interview_sessions",
        ["source_session_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_interview_sessions_source_session_id",
        "interview_sessions",
        ["source_session_id"],
    )
    op.create_index("ix_interview_sessions_mode", "interview_sessions", ["mode"])


def downgrade() -> None:
    op.drop_index("ix_interview_sessions_mode", table_name="interview_sessions")
    op.drop_index(
        "ix_interview_sessions_source_session_id",
        table_name="interview_sessions",
    )
    op.drop_constraint(
        "fk_interview_sessions_source_session_id_interview_sessions",
        "interview_sessions",
        type_="foreignkey",
    )
    op.drop_column("interview_sessions", "practice_focus")
    op.drop_column("interview_sessions", "mode")
    op.drop_column("interview_sessions", "source_session_id")
