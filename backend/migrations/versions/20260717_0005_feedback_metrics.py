"""Add user feedback and persistent interview performance metrics."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260717_0005"
down_revision: str | Sequence[str] | None = "20260717_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("interview_sessions", sa.Column("first_token_ms", sa.Integer(), nullable=True))
    op.add_column(
        "interview_sessions", sa.Column("report_generation_ms", sa.Integer(), nullable=True)
    )
    op.add_column("interview_sessions", sa.Column("finish_reason", sa.String(20), nullable=True))

    op.create_table(
        "question_feedbacks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issue_type", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_question_feedbacks_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_question_feedbacks_session_id_interview_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["interview_messages.id"],
            name="fk_question_feedbacks_message_id_interview_messages",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_question_feedbacks"),
        sa.UniqueConstraint("owner_id", "message_id", name="uq_question_feedbacks_owner_message"),
    )
    op.create_index("ix_question_feedbacks_owner_id", "question_feedbacks", ["owner_id"])
    op.create_index("ix_question_feedbacks_session_id", "question_feedbacks", ["session_id"])
    op.create_index("ix_question_feedbacks_message_id", "question_feedbacks", ["message_id"])
    op.create_index(
        "ix_question_feedbacks_session_created",
        "question_feedbacks",
        ["session_id", "created_at"],
    )

    op.create_table(
        "interview_feedbacks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_interview_feedbacks_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_interview_feedbacks_session_id_interview_sessions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_feedbacks"),
        sa.UniqueConstraint("owner_id", "session_id", name="uq_interview_feedbacks_owner_session"),
    )
    op.create_index("ix_interview_feedbacks_owner_id", "interview_feedbacks", ["owner_id"])
    op.create_index("ix_interview_feedbacks_session_id", "interview_feedbacks", ["session_id"])


def downgrade() -> None:
    op.drop_table("interview_feedbacks")
    op.drop_table("question_feedbacks")
    op.drop_column("interview_sessions", "finish_reason")
    op.drop_column("interview_sessions", "report_generation_ms")
    op.drop_column("interview_sessions", "first_token_ms")
