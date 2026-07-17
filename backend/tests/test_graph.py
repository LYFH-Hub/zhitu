from typing import Any

import pytest

from app.graph.workflow import InterviewGraph, InterviewGraphState


class FakeLLM:
    async def complete_json(
        self,
        _messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        assert temperature == 0.2
        return {"reason": "缺少实现细节", "need_follow_up": True}


@pytest.mark.asyncio
async def test_start_routes_to_question() -> None:
    graph = InterviewGraph(FakeLLM())  # type: ignore[arg-type]
    state = InterviewGraphState(
        action="start",
        skill_name="AI应用",
        difficulty="实习",
        focus_areas="RAG、Agent",
        context="FastAPI 项目",
        history="暂无对话",
        question_count=0,
        target_question_count=8,
        follow_up_count=0,
        recent_questions="暂无",
    )

    result = await graph.run(state)

    assert result["response_kind"] == "question"
    assert "AI应用" in result["user_prompt"]


@pytest.mark.asyncio
async def test_weak_answer_routes_to_follow_up() -> None:
    graph = InterviewGraph(FakeLLM())  # type: ignore[arg-type]
    state = InterviewGraphState(
        action="answer",
        skill_name="Java后端",
        difficulty="实习",
        focus_areas="Java、Spring Boot",
        context="Spring Boot",
        history="面试官：介绍一下项目",
        current_question="介绍一下项目",
        answer="我用了 Spring Boot。",
        question_count=1,
        target_question_count=8,
        follow_up_count=0,
    )

    result = await graph.run(state)

    assert result["response_kind"] == "follow_up"
    assert result["decision"]["need_follow_up"] is True
    assert "缺少实现细节" in result["user_prompt"]
