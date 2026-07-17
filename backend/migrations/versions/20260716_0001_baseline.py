"""Create the V2 interview platform schema and adopt legacy V1 databases."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "20260716_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    if not inspector.has_table("resumes"):
        op.create_table(
            "resumes",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("filename", sa.String(255), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("parser", sa.String(30), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id", name="pk_resumes"),
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("resume_chunks"):
        op.create_table(
            "resume_chunks",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", Vector(1024), nullable=False),
            sa.ForeignKeyConstraint(
                ["resume_id"],
                ["resumes.id"],
                name="fk_resume_chunks_resume_id_resumes",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name="pk_resume_chunks"),
        )
        op.create_index("ix_resume_chunks_resume_id", "resume_chunks", ["resume_id"])
        op.create_index(
            "ix_resume_chunks_resume_chunk",
            "resume_chunks",
            ["resume_id", "chunk_index"],
            unique=True,
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("interview_sessions"):
        op.create_table(
            "interview_sessions",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("resume_filename", sa.String(255), nullable=True),
            sa.Column("skill_id", sa.String(40), nullable=False),
            sa.Column("skill_name", sa.String(50), nullable=False),
            sa.Column("position", sa.String(50), nullable=False),
            sa.Column("difficulty", sa.String(20), nullable=False),
            sa.Column("target_question_count", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False),
            sa.Column("current_question", sa.Text(), nullable=True),
            sa.Column("question_count", sa.Integer(), nullable=False),
            sa.Column("follow_up_count", sa.Integer(), nullable=False),
            sa.Column("latest_evaluation", postgresql.JSONB(), nullable=True),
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
                ["resume_id"],
                ["resumes.id"],
                name="fk_interview_sessions_resume_id_resumes",
                ondelete="SET NULL",
            ),
            sa.PrimaryKeyConstraint("id", name="pk_interview_sessions"),
        )
        op.create_index("ix_interview_sessions_resume_id", "interview_sessions", ["resume_id"])
        op.create_index("ix_interview_sessions_skill_id", "interview_sessions", ["skill_id"])
        op.create_index("ix_interview_sessions_status", "interview_sessions", ["status"])
        op.create_index(
            "ix_interview_sessions_status_created",
            "interview_sessions",
            ["status", "created_at"],
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("interview_messages"):
        op.create_table(
            "interview_messages",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("role", sa.String(20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("kind", sa.String(30), nullable=False),
            sa.Column("score", sa.Integer(), nullable=True),
            sa.Column("question_index", sa.Integer(), nullable=True),
            sa.Column("evaluation", postgresql.JSONB(), nullable=True),
            sa.Column("reference_answer", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["session_id"],
                ["interview_sessions.id"],
                name="fk_interview_messages_session_id_interview_sessions",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name="pk_interview_messages"),
        )
        op.create_index(
            "ix_interview_messages_session_created",
            "interview_messages",
            ["session_id", "created_at"],
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("interview_reports"):
        op.create_table(
            "interview_reports",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("overall_score", sa.Integer(), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("strengths", postgresql.JSONB(), nullable=False),
            sa.Column("weaknesses", postgresql.JSONB(), nullable=False),
            sa.Column("suggestions", postgresql.JSONB(), nullable=False),
            sa.Column("markdown", sa.Text(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["session_id"],
                ["interview_sessions.id"],
                name="fk_interview_reports_session_id_interview_sessions",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name="pk_interview_reports"),
            sa.UniqueConstraint("session_id", name="uq_interview_reports_session_id"),
        )

    _adopt_legacy_v1_schema()


def _adopt_legacy_v1_schema() -> None:
    statements = (
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS resume_filename VARCHAR(255)",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS skill_id "
        "VARCHAR(40) DEFAULT 'ai-application' NOT NULL",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS skill_name "
        "VARCHAR(50) DEFAULT 'AI应用' NOT NULL",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS target_question_count "
        "INTEGER DEFAULT 8 NOT NULL",
        "UPDATE interview_sessions AS sessions SET resume_filename = resumes.filename "
        "FROM resumes WHERE sessions.resume_id = resumes.id "
        "AND sessions.resume_filename IS NULL",
        "ALTER TABLE interview_sessions ALTER COLUMN resume_id DROP NOT NULL",
        "ALTER TABLE interview_sessions DROP CONSTRAINT IF EXISTS "
        "fk_interview_sessions_resume_id_resumes",
        "ALTER TABLE interview_sessions DROP CONSTRAINT IF EXISTS "
        "interview_sessions_resume_id_fkey",
        "ALTER TABLE interview_sessions ADD CONSTRAINT "
        "fk_interview_sessions_resume_id_resumes FOREIGN KEY (resume_id) "
        "REFERENCES resumes(id) ON DELETE SET NULL",
        "CREATE INDEX IF NOT EXISTS ix_interview_sessions_skill_id "
        "ON interview_sessions (skill_id)",
        "ALTER TABLE interview_messages ADD COLUMN IF NOT EXISTS question_index INTEGER",
        "ALTER TABLE interview_messages ADD COLUMN IF NOT EXISTS evaluation JSONB",
        "ALTER TABLE interview_messages ADD COLUMN IF NOT EXISTS reference_answer TEXT",
    )
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("interview_reports")
    op.drop_table("interview_messages")
    op.drop_table("interview_sessions")
    op.drop_table("resume_chunks")
    op.drop_table("resumes")
