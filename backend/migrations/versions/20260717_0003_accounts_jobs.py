"""Add accounts, ownership and durable resume processing jobs."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260717_0003"
down_revision: str | Sequence[str] | None = "20260717_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(50), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.add_column("resumes", sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_resumes_owner_id_users", "resumes", "users", ["owner_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_resumes_owner_id", "resumes", ["owner_id"])

    op.add_column(
        "interview_sessions", sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_interview_sessions_owner_id_users",
        "interview_sessions",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_interview_sessions_owner_id", "interview_sessions", ["owner_id"])

    op.create_table(
        "resume_processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(255), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_resume_processing_jobs_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_resume_processing_jobs_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_processing_jobs"),
    )
    op.create_index("ix_resume_processing_jobs_owner_id", "resume_processing_jobs", ["owner_id"])
    op.create_index("ix_resume_processing_jobs_status", "resume_processing_jobs", ["status"])


def downgrade() -> None:
    op.drop_table("resume_processing_jobs")
    op.drop_index("ix_interview_sessions_owner_id", table_name="interview_sessions")
    op.drop_constraint(
        "fk_interview_sessions_owner_id_users", "interview_sessions", type_="foreignkey"
    )
    op.drop_column("interview_sessions", "owner_id")
    op.drop_index("ix_resumes_owner_id", table_name="resumes")
    op.drop_constraint("fk_resumes_owner_id_users", "resumes", type_="foreignkey")
    op.drop_column("resumes", "owner_id")
    op.drop_table("users")
