import io
import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from sqlalchemy import func, select

from app.core.config import Settings
from app.database.session import AsyncSessionFactory
from app.main import app
from app.models.interview import InterviewSession
from app.models.user import User
from app.services.resume import ResumeService
from app.tasks.resume import process_resume_job

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION") != "1",
    reason="Set RUN_INTEGRATION=1 with PostgreSQL and Redis running",
)


class FakeLLM:
    def __init__(self) -> None:
        self.settings = Settings(_env_file=None, dashscope_api_key="smoke-test-key")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * 1024
            vector[sum(text.encode("utf-8")) % 1024] = 1.0
            vectors.append(vector)
        return vectors

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        if "最终评价" in messages[-1]["content"]:
            return {
                "overall_score": 78,
                "summary": "候选人能够说明项目主流程，岗位基础匹配。",
                "strengths": ["能够描述主要实现", "回答结构清楚"],
                "weaknesses": ["缺少异常场景", "缺少量化结果"],
                "suggestions": ["补充失败案例", "整理架构图", "练习项目讲解"],
                "dimensions": {
                    "技术基础": 80,
                    "项目深度": 72,
                    "工程能力": 76,
                    "表达结构": 82,
                    "量化意识": 60,
                },
                "questions": [
                    {
                        "question_index": 1,
                        "score": 78,
                        "evaluation": "回答说明了核心流程，但缺少异常场景。",
                        "strengths": ["能够描述主要实现"],
                        "improvements": ["补充量化结果"],
                        "reference_answer": "先切分并向量化文档，再召回相关片段交给模型生成。",
                    }
                ],
            }
        return {"reason": "回答充分，可以进入下一题。", "need_follow_up": False}

    async def stream_text(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.6,
    ) -> AsyncIterator[str]:
        text = "请结合简历中的项目，说明你如何设计一次完整的 RAG 检索流程？"
        for start in range(0, len(text), 12):
            yield text[start : start + 12]


def make_text_pdf() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    lines = [
        "Candidate Resume for integration smoke test",
        "Experience: built a FastAPI service with PostgreSQL and Redis.",
        "Project: implemented retrieval augmented generation with vector search.",
        "Testing: wrote API tests and measured retrieval quality.",
    ]
    for index, line in enumerate(lines):
        pdf.drawString(60, 760 - index * 28, line)
    pdf.save()
    return buffer.getvalue()


async def process_uploaded_resume(job_id: str, owner_id: str) -> None:
    async with AsyncSessionFactory() as session:
        await ResumeService(session, FakeLLM(), uuid.UUID(owner_id)).process_job(uuid.UUID(job_id))


async def account_record_counts(owner_id: str) -> tuple[int, int]:
    async with AsyncSessionFactory() as session:
        user_count = await session.scalar(
            select(func.count(User.id)).where(User.id == uuid.UUID(owner_id))
        )
        interview_count = await session.scalar(
            select(func.count(InterviewSession.id)).where(
                InterviewSession.owner_id == uuid.UUID(owner_id)
            )
        )
        return int(user_count or 0), int(interview_count or 0)


@pytest.mark.integration
def test_full_http_flow_with_real_infrastructure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(process_resume_job, "delay", lambda _job_id: None)
    with TestClient(app) as client:
        app.state.llm = FakeLLM()
        email = f"integration-{uuid.uuid4()}@example.com"
        registered = client.post(
            "/api/auth/register",
            json={"email": email, "display_name": "集成测试", "password": "test-password-123"},
        )
        assert registered.status_code == 201, registered.text
        account = registered.json()
        headers = {"Authorization": f"Bearer {account['access_token']}"}
        assert client.get("/api/auth/me", headers=headers).status_code == 200
        assert client.get("/api/resumes").status_code == 401
        built_in_roles = client.get("/api/roles", headers=headers)
        assert built_in_roles.status_code == 200
        assert len(built_in_roles.json()) >= 9
        custom_role = client.post(
            "/api/roles",
            headers=headers,
            json={
                "title": "高校RAG应用实习生",
                "skill_id": "ai-application",
                "summary": "面向高校政策问答的RAG应用开发",
                "responsibilities": "负责文档解析、向量检索、提示词设计、接口开发与检索效果评测。",
                "skills": ["Python", "FastAPI", "RAG", "PGVector"],
            },
        )
        assert custom_role.status_code == 201, custom_role.text
        custom_role_id = custom_role.json()["id"]

        filename = f"smoke-{uuid.uuid4()}.pdf"
        upload = client.post(
            "/api/resumes",
            files={"file": (filename, make_text_pdf(), "application/pdf")},
            headers=headers,
        )
        assert upload.status_code == 202, upload.text
        job_id = upload.json()["job_id"]
        assert client.portal is not None
        client.portal.call(process_uploaded_resume, job_id, account["user"]["id"])
        job = client.get(f"/api/resumes/jobs/{job_id}", headers=headers)
        assert job.status_code == 200, job.text
        assert job.json()["status"] == "SUCCEEDED"
        resume_id = job.json()["resume_id"]
        resumes = client.get("/api/resumes", headers=headers).json()
        resume = next(item for item in resumes if item["id"] == resume_id)
        assert resume["chunk_count"] >= 1
        recommendations = client.get(
            f"/api/roles/recommendations?resume_id={resume_id}", headers=headers
        )
        assert recommendations.status_code == 200, recommendations.text
        assert len(recommendations.json()) == 3
        assert recommendations.json()[0]["evidence"]

        created = client.post(
            "/api/interviews",
            json={
                "resume_id": resume["id"],
                "target_role_id": custom_role_id,
                "skill_id": "ai-application",
                "difficulty": "实习",
                "question_count": 8,
                "interview_round": "技术二面",
                "pressure_mode": True,
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        assert created.json()["position"] == "高校RAG应用实习生"
        assert created.json()["target_role_snapshot"]["title"] == "高校RAG应用实习生"
        assert created.json()["interview_round"] == "技术二面"
        session_id = created.json()["id"]

        started = client.post(f"/api/interviews/{session_id}/start/stream", headers=headers)
        assert started.status_code == 200
        assert "event: token" in started.text
        assert "event: complete" in started.text

        started_detail = client.get(f"/api/interviews/{session_id}", headers=headers).json()
        first_question_id = next(
            item["id"] for item in started_detail["messages"] if item["role"] == "assistant"
        )
        question_feedback = client.post(
            f"/api/interviews/{session_id}/questions/{first_question_id}/feedback",
            headers=headers,
            json={"issue_type": "相关", "comment": "题目与岗位方向一致"},
        )
        assert question_feedback.status_code == 200, question_feedback.text
        assert question_feedback.json()["issue_type"] == "相关"
        unfinished_feedback = client.post(
            f"/api/interviews/{session_id}/feedback",
            headers=headers,
            json={"rating": 4, "comment": "流程清楚"},
        )
        assert unfinished_feedback.status_code == 409

        answered = client.post(
            f"/api/interviews/{session_id}/answer/stream",
            json={"answer": "我先切分文档并生成向量，再通过余弦相似度召回相关片段。"},
            headers=headers,
        )
        assert answered.status_code == 200
        assert '"kind": "question"' in answered.text

        ordered_detail = client.get(f"/api/interviews/{session_id}", headers=headers)
        ordered_messages = ordered_detail.json()["messages"]
        assert [(item["question_index"], item["role"]) for item in ordered_messages[:3]] == [
            (1, "assistant"),
            (1, "user"),
            (2, "assistant"),
        ]

        finished = client.post(f"/api/interviews/{session_id}/finish/stream", headers=headers)
        assert finished.status_code == 200
        assert '"kind": "report"' in finished.text

        report = client.get(f"/api/reports/{session_id}", headers=headers)
        assert report.status_code == 200
        assert report.json()["overall_score"] == 78
        assert report.json()["dimensions"]["工程能力"] == 76
        assert report.json()["question_reviews"][0]["reference_answer"]

        detail_after_finish = client.get(f"/api/interviews/{session_id}", headers=headers).json()
        assert detail_after_finish["first_token_ms"] is not None
        assert detail_after_finish["report_generation_ms"] is not None
        assert detail_after_finish["finish_reason"] == "EARLY"
        interview_feedback = client.post(
            f"/api/interviews/{session_id}/feedback",
            headers=headers,
            json={"rating": 4, "comment": "报告建议可以直接执行"},
        )
        assert interview_feedback.status_code == 200, interview_feedback.text
        updated_question_feedback = client.post(
            f"/api/interviews/{session_id}/questions/{first_question_id}/feedback",
            headers=headers,
            json={"issue_type": "太难", "comment": "需要更多项目经验"},
        )
        assert updated_question_feedback.status_code == 200
        feedback = client.get(f"/api/interviews/{session_id}/feedback", headers=headers)
        assert feedback.status_code == 200
        assert feedback.json()["interview"]["rating"] == 4
        assert feedback.json()["questions"][0]["issue_type"] == "太难"
        stats = client.get("/api/interviews/stats", headers=headers)
        assert stats.status_code == 200
        assert stats.json()["p95_first_token_ms"] >= 0
        assert stats.json()["average_feedback_rating"] > 0
        assert stats.json()["question_feedback_count"] >= 1
        assert stats.json()["interview_feedback_count"] >= 1

        pdf = client.get(f"/api/reports/{session_id}/pdf", headers=headers)
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF")

        focused = client.post(f"/api/interviews/{session_id}/practice", headers=headers)
        assert focused.status_code == 201, focused.text
        focused_data = focused.json()
        assert focused_data["mode"] == "FOCUSED"
        assert focused_data["source_session_id"] == session_id
        assert focused_data["practice_focus"]
        focused_id = focused_data["id"]
        client.post(f"/api/interviews/{focused_id}/start/stream", headers=headers)
        client.post(
            f"/api/interviews/{focused_id}/answer/stream",
            json={"answer": "我会补充失败场景、监控指标和量化验证方法。"},
            headers=headers,
        )
        client.post(f"/api/interviews/{focused_id}/finish/stream", headers=headers)
        analytics = client.get("/api/interviews/analytics", headers=headers)
        assert analytics.status_code == 200
        assert analytics.json()["focused_sessions"] >= 1
        assert analytics.json()["average_improvement"] is not None

        second = client.post(
            "/api/auth/register",
            json={
                "email": f"other-{uuid.uuid4()}@example.com",
                "display_name": "其他用户",
                "password": "test-password-456",
            },
        ).json()
        other_headers = {"Authorization": f"Bearer {second['access_token']}"}
        assert (
            client.delete(f"/api/roles/{custom_role_id}", headers=other_headers).status_code == 404
        )
        assert client.get(f"/api/resumes/{resume['id']}", headers=other_headers).status_code == 404
        assert client.get(f"/api/interviews/{session_id}", headers=other_headers).status_code == 404
        assert client.get(f"/api/reports/{session_id}", headers=other_headers).status_code == 404
        assert (
            client.get(f"/api/interviews/{session_id}/feedback", headers=other_headers).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/interviews/{session_id}/questions/{first_question_id}/feedback",
                headers=other_headers,
                json={"issue_type": "相关"},
            ).status_code
            == 404
        )

        assert client.delete(f"/api/roles/{custom_role_id}", headers=headers).status_code == 204
        preserved_role = client.get(f"/api/interviews/{session_id}", headers=headers).json()
        assert preserved_role["target_role_id"] is None
        assert preserved_role["target_role_snapshot"]["title"] == "高校RAG应用实习生"
        assert preserved_role["duration_minutes"] is not None

        deleted_resume = client.delete(f"/api/resumes/{resume['id']}", headers=headers)
        assert deleted_resume.status_code == 204
        preserved = client.get(f"/api/interviews/{session_id}", headers=headers)
        assert preserved.status_code == 200
        assert preserved.json()["resume_id"] is None
        assert preserved.json()["resume_filename"] == filename
        assert client.delete(f"/api/interviews/{focused_id}", headers=headers).status_code == 204
        deleted_interview = client.delete(f"/api/interviews/{session_id}", headers=headers)
        assert deleted_interview.status_code == 204

        general = client.post(
            "/api/interviews",
            json={
                "resume_id": None,
                "skill_id": "python-backend",
                "difficulty": "实习",
                "question_count": 8,
            },
            headers=headers,
        )
        assert general.status_code == 201, general.text
        general_id = general.json()["id"]
        general_start = client.post(f"/api/interviews/{general_id}/start/stream", headers=headers)
        assert general_start.status_code == 200
        assert "event: token" in general_start.text
        general_detail = client.get(f"/api/interviews/{general_id}", headers=headers)
        assert general_detail.json()["resume_id"] is None
        assert client.delete(f"/api/interviews/{general_id}", headers=headers).status_code == 204
        metrics = client.get("/api/metrics")
        assert metrics.status_code == 200
        assert "career_http_requests_total" in metrics.text

        delete_email = f"delete-{uuid.uuid4()}@example.com"
        deletion_account = client.post(
            "/api/auth/register",
            json={
                "email": delete_email,
                "display_name": "注销测试",
                "password": "delete-password-123",
            },
        ).json()
        deletion_headers = {"Authorization": f"Bearer {deletion_account['access_token']}"}
        deletion_interview = client.post(
            "/api/interviews",
            json={
                "resume_id": None,
                "skill_id": "python-backend",
                "difficulty": "实习",
                "question_count": 8,
            },
            headers=deletion_headers,
        )
        assert deletion_interview.status_code == 201
        rejected_deletion = client.request(
            "DELETE",
            "/api/auth/account",
            headers=deletion_headers,
            json={"password": "wrong-password", "confirmation": "DELETE"},
        )
        assert rejected_deletion.status_code == 401
        deleted_account = client.request(
            "DELETE",
            "/api/auth/account",
            headers=deletion_headers,
            json={"password": "delete-password-123", "confirmation": "DELETE"},
        )
        assert deleted_account.status_code == 204, deleted_account.text
        assert client.get("/api/auth/me", headers=deletion_headers).status_code == 401
        assert client.portal is not None
        counts = client.portal.call(account_record_counts, deletion_account["user"]["id"])
        assert counts == (0, 0)
