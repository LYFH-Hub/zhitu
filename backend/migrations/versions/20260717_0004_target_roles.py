# ruff: noqa: E501
"""Add target roles, interview scenarios and ability dimensions."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260717_0004"
down_revision: str | Sequence[str] | None = "20260717_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUILTIN_ROLES = [
    {
        "id": "10000000-0000-0000-0000-000000000001",
        "title": "AI应用开发实习生",
        "skill_id": "ai-application",
        "summary": "面向大模型应用、RAG与智能体开发",
        "responsibilities": "使用Python开发大模型应用，完成Prompt设计、RAG检索、工具调用、接口服务化和效果评测。",
        "skills": ["Python", "FastAPI", "RAG", "Prompt", "向量数据库"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000002",
        "title": "RAG应用开发实习生",
        "skill_id": "ai-application",
        "summary": "聚焦文档解析、检索与生成质量",
        "responsibilities": "负责文档切分、Embedding、向量检索、召回评测与大模型回答链路的开发和优化。",
        "skills": ["RAG", "Embedding", "PGVector", "检索评测", "LLM"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000003",
        "title": "Python后端开发实习生",
        "skill_id": "python-backend",
        "summary": "Python Web服务与数据系统开发",
        "responsibilities": "使用Python开发后端接口，完成数据库设计、缓存、异步任务、异常处理与自动化测试。",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "测试"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000004",
        "title": "Java后端开发实习生",
        "skill_id": "java-backend",
        "summary": "Java服务端与常用中间件开发",
        "responsibilities": "参与Java后端业务开发，负责接口、数据库、缓存、事务和常见性能问题处理。",
        "skills": ["Java", "Spring Boot", "MySQL", "Redis", "事务"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000005",
        "title": "前端开发实习生",
        "skill_id": "frontend",
        "summary": "现代Web界面与交互开发",
        "responsibilities": "使用Vue或React完成业务页面、组件封装、接口联调、状态管理和性能优化。",
        "skills": ["JavaScript", "TypeScript", "Vue", "CSS", "接口联调"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000006",
        "title": "算法工程实习生",
        "skill_id": "algorithm",
        "summary": "算法基础、数据处理与模型应用",
        "responsibilities": "完成数据处理、算法实现、复杂度分析、实验评估和模型工程化辅助工作。",
        "skills": ["Python", "数据结构", "算法", "机器学习", "实验评估"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000007",
        "title": "软件测试实习生",
        "skill_id": "software-testing",
        "summary": "功能测试、接口测试与质量保障",
        "responsibilities": "参与需求分析和测试设计，执行功能、接口与回归测试，跟踪缺陷并输出测试报告。",
        "skills": ["测试用例", "接口测试", "缺陷管理", "SQL", "回归测试"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000008",
        "title": "测试开发实习生",
        "skill_id": "test-development",
        "summary": "自动化测试与测试平台开发",
        "responsibilities": "开发接口和UI自动化测试，维护测试工具、持续集成流程和质量数据。",
        "skills": ["Python", "自动化测试", "Pytest", "CI", "测试平台"],
    },
    {
        "id": "10000000-0000-0000-0000-000000000009",
        "title": "后端系统设计训练岗位",
        "skill_id": "system-design",
        "summary": "面向初中级后端的系统设计训练",
        "responsibilities": "围绕服务拆分、数据存储、缓存、异步处理、可观测性和故障恢复设计后端系统。",
        "skills": ["系统设计", "缓存", "消息队列", "数据库", "可观测性"],
    },
]


def upgrade() -> None:
    op.create_table(
        "target_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("skill_id", sa.String(40), nullable=False),
        sa.Column("summary", sa.String(255), nullable=False),
        sa.Column("responsibilities", sa.Text(), nullable=False),
        sa.Column("skills", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_target_roles_owner_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_target_roles"),
    )
    op.create_index("ix_target_roles_owner_id", "target_roles", ["owner_id"])
    op.create_index("ix_target_roles_skill_id", "target_roles", ["skill_id"])
    op.bulk_insert(
        sa.table(
            "target_roles",
            sa.column("id", postgresql.UUID(as_uuid=True)),
            sa.column("owner_id", postgresql.UUID(as_uuid=True)),
            sa.column("title", sa.String()),
            sa.column("skill_id", sa.String()),
            sa.column("summary", sa.String()),
            sa.column("responsibilities", sa.Text()),
            sa.column("skills", postgresql.JSONB()),
        ),
        [{**item, "owner_id": None} for item in BUILTIN_ROLES],
    )

    op.add_column(
        "interview_sessions",
        sa.Column("target_role_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "interview_sessions", sa.Column("target_role_snapshot", postgresql.JSONB(), nullable=True)
    )
    op.add_column(
        "interview_sessions",
        sa.Column("interview_round", sa.String(20), server_default="技术一面", nullable=False),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("pressure_mode", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "interview_sessions", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "interview_sessions", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_interview_sessions_target_role_id_target_roles",
        "interview_sessions",
        "target_roles",
        ["target_role_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_interview_sessions_target_role_id", "interview_sessions", ["target_role_id"]
    )
    op.add_column(
        "interview_reports",
        sa.Column("dimensions", postgresql.JSONB(), server_default="{}", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("interview_reports", "dimensions")
    op.drop_index("ix_interview_sessions_target_role_id", table_name="interview_sessions")
    op.drop_constraint(
        "fk_interview_sessions_target_role_id_target_roles",
        "interview_sessions",
        type_="foreignkey",
    )
    op.drop_column("interview_sessions", "completed_at")
    op.drop_column("interview_sessions", "started_at")
    op.drop_column("interview_sessions", "pressure_mode")
    op.drop_column("interview_sessions", "interview_round")
    op.drop_column("interview_sessions", "target_role_snapshot")
    op.drop_column("interview_sessions", "target_role_id")
    op.drop_table("target_roles")
