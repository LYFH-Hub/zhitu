from __future__ import annotations

import logging
import re
import time
import uuid
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, NotFoundError
from app.domain.interview import (
    ABILITY_DIMENSIONS,
    DEFAULT_QUESTION_COUNT,
    InterviewMode,
    InterviewStatus,
)
from app.graph import InterviewGraph, InterviewGraphState
from app.llm.client import LLMClient
from app.models.interview import InterviewMessage, InterviewReport, InterviewSession
from app.repositories.interview import InterviewRepository
from app.repositories.resume import ResumeRepository
from app.repositories.role import RoleRepository
from app.schemas.interview import (
    DimensionAverageResponse,
    InterviewAnalyticsResponse,
    InterviewCreateRequest,
    InterviewCreateResponse,
    InterviewDetailResponse,
    InterviewListItemResponse,
    InterviewStatsResponse,
    QuestionReviewResponse,
    ScoreTrendResponse,
    SkillAnalyticsResponse,
    WeakPointResponse,
)
from app.services.cache import InterviewCache
from app.services.sse import sse_event
from app.skills import get_skill

logger = logging.getLogger(__name__)


class InterviewService:
    def __init__(
        self,
        session: AsyncSession,
        llm: LLMClient,
        cache: InterviewCache,
        owner_id: uuid.UUID,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.llm = llm
        self.cache = cache
        self.owner_id = owner_id
        self.settings = settings or get_settings()
        self.interviews = InterviewRepository(session)
        self.resumes = ResumeRepository(session)
        self.roles = RoleRepository(session)
        self.graph = InterviewGraph(llm)

    async def create(self, request: InterviewCreateRequest) -> InterviewCreateResponse:
        target_role = None
        if request.target_role_id:
            target_role = await self.roles.get_accessible(request.target_role_id, self.owner_id)
            if target_role is None:
                raise NotFoundError("目标岗位不存在")
        effective_skill_id = target_role.skill_id if target_role else request.skill_id
        skill = get_skill(effective_skill_id)
        if skill is None:
            raise AppError("面试方向不存在", code="INVALID_SKILL", status_code=422)
        resume = None
        if request.resume_id:
            resume = await self.resumes.get_for_owner(request.resume_id, self.owner_id)
            if resume is None:
                raise NotFoundError("简历不存在，请重新选择")
        interview = InterviewSession(
            owner_id=self.owner_id,
            target_role_id=target_role.id if target_role else None,
            target_role_snapshot=(self._role_snapshot(target_role) if target_role else None),
            resume_id=resume.id if resume else None,
            resume_filename=resume.filename if resume else None,
            skill_id=skill.id,
            skill_name=skill.name,
            position=target_role.title if target_role else skill.name,
            difficulty=request.difficulty.value,
            interview_round=request.interview_round.value,
            pressure_mode=request.pressure_mode,
            target_question_count=request.question_count,
            status=InterviewStatus.CREATED.value,
        )
        self.interviews.add(interview)
        await self.session.commit()
        await self.session.refresh(interview)
        await self._cache_snapshot(interview)
        return InterviewCreateResponse.model_validate(interview)

    async def get_detail(self, session_id: uuid.UUID) -> InterviewDetailResponse:
        interview = await self._require_interview(session_id)
        response = InterviewDetailResponse.model_validate(interview)
        return response.model_copy(
            update={
                "question_reviews": self.build_question_reviews(interview),
                "duration_minutes": self._duration_minutes(interview),
            }
        )

    async def list(
        self,
        *,
        query: str = "",
        status: str | None = None,
        skill_id: str | None = None,
    ) -> list[InterviewListItemResponse]:
        interviews = await self.interviews.list_interviews(
            owner_id=self.owner_id,
            query=query,
            status=status,
            skill_id=skill_id,
        )
        return [
            InterviewListItemResponse.model_validate(item).model_copy(
                update={
                    "overall_score": item.report.overall_score if item.report else None,
                    "duration_minutes": self._duration_minutes(item),
                }
            )
            for item in interviews
        ]

    async def stats(self) -> InterviewStatsResponse:
        total, completed, in_progress, average_score = await self.interviews.stats(self.owner_id)
        (
            started,
            average_duration,
            p95_first_token,
            average_rating,
            question_feedback_count,
            interview_feedback_count,
        ) = await self.interviews.operational_stats(self.owner_id)
        return InterviewStatsResponse(
            total=total,
            completed=completed,
            in_progress=in_progress,
            average_score=average_score,
            started=started,
            completion_rate=round(completed / started * 100) if started else 0,
            average_duration_minutes=average_duration,
            p95_first_token_ms=p95_first_token,
            average_feedback_rating=average_rating,
            question_feedback_count=question_feedback_count,
            interview_feedback_count=interview_feedback_count,
        )

    async def analytics(self) -> InterviewAnalyticsResponse:
        sessions = await self.interviews.completed_for_analytics(self.owner_id)
        grouped: dict[str, list[InterviewSession]] = defaultdict(list)
        weak_points: Counter[str] = Counter()
        by_id = {item.id: item for item in sessions}
        improvements: list[int] = []
        dimension_scores: dict[str, list[int]] = defaultdict(list)

        for item in sessions:
            grouped[item.skill_id].append(item)
            if item.report:
                for name, score in item.report.dimensions.items():
                    if name in ABILITY_DIMENSIONS:
                        dimension_scores[name].append(int(score))
                weak_points.update(
                    value.strip() for value in item.report.weaknesses if value.strip()
                )
            for message in item.messages:
                evaluation = message.evaluation or {}
                weak_points.update(
                    str(value).strip()
                    for value in evaluation.get("improvements", [])
                    if str(value).strip()
                )
            if item.source_session_id and item.report:
                source = by_id.get(item.source_session_id)
                if source and source.report:
                    improvements.append(item.report.overall_score - source.report.overall_score)

        skill_stats = []
        for skill_id, items in grouped.items():
            scores = [item.report.overall_score for item in items if item.report]
            if not scores:
                continue
            skill_stats.append(
                SkillAnalyticsResponse(
                    skill_id=skill_id,
                    skill_name=items[-1].skill_name,
                    sessions=len(scores),
                    average_score=round(sum(scores) / len(scores)),
                    latest_score=scores[-1],
                )
            )
        skill_stats.sort(key=lambda item: (-item.sessions, item.skill_name))

        trend = [
            ScoreTrendResponse(
                session_id=item.id,
                skill_name=item.skill_name,
                mode=item.mode,
                score=item.report.overall_score,
                created_at=item.created_at,
            )
            for item in sessions[-12:]
            if item.report
        ]
        return InterviewAnalyticsResponse(
            skill_stats=skill_stats,
            score_trend=trend,
            weak_points=[
                WeakPointResponse(text=text, count=count)
                for text, count in weak_points.most_common(6)
            ],
            focused_sessions=sum(item.mode == InterviewMode.FOCUSED.value for item in sessions),
            average_improvement=(
                round(sum(improvements) / len(improvements)) if improvements else None
            ),
            dimension_averages=[
                DimensionAverageResponse(
                    name=name,
                    average_score=round(sum(dimension_scores[name]) / len(dimension_scores[name])),
                )
                for name in ABILITY_DIMENSIONS
                if dimension_scores[name]
            ],
        )

    async def create_focused_practice(
        self,
        source_session_id: uuid.UUID,
    ) -> InterviewCreateResponse:
        source = await self._require_interview(source_session_id)
        if source.status != InterviewStatus.FINISHED.value or source.report is None:
            raise AppError(
                "完成面试并生成报告后才能开始专项复训",
                code="REPORT_REQUIRED",
                status_code=409,
            )

        reviews = sorted(
            self.build_question_reviews(source),
            key=lambda item: item.score if item.score is not None else 0,
        )
        candidates = [*source.report.weaknesses[:3]]
        for review in reviews[:3]:
            candidates.extend(review.improvements[:2])
            candidates.append(f"问题“{review.question[:70]}”对应的核心知识")
        focus = list(dict.fromkeys(item.strip() for item in candidates if item.strip()))[:6]
        if not focus:
            focus = ["技术原理说明", "结合项目给出实现细节", "回答结构化表达"]

        interview = InterviewSession(
            owner_id=self.owner_id,
            source_session_id=source.id,
            target_role_id=source.target_role_id,
            target_role_snapshot=source.target_role_snapshot,
            resume_id=source.resume_id,
            resume_filename=source.resume_filename,
            skill_id=source.skill_id,
            skill_name=source.skill_name,
            position=source.position,
            difficulty=source.difficulty,
            interview_round=source.interview_round,
            pressure_mode=source.pressure_mode,
            target_question_count=DEFAULT_QUESTION_COUNT,
            mode=InterviewMode.FOCUSED.value,
            practice_focus=focus,
            status=InterviewStatus.CREATED.value,
        )
        self.interviews.add(interview)
        await self.session.commit()
        await self.session.refresh(interview)
        await self._cache_snapshot(interview)
        return InterviewCreateResponse.model_validate(interview)

    async def restart(self, session_id: uuid.UUID) -> InterviewCreateResponse:
        interview = await self._require_interview(session_id)
        await self.interviews.reset(interview)
        interview.status = InterviewStatus.CREATED.value
        interview.current_question = None
        interview.question_count = 0
        interview.follow_up_count = 0
        interview.latest_evaluation = None
        interview.started_at = None
        interview.completed_at = None
        interview.first_token_ms = None
        interview.report_generation_ms = None
        interview.finish_reason = None
        await self.session.commit()
        await self._cache_snapshot(interview)
        return InterviewCreateResponse.model_validate(interview)

    async def delete(self, session_id: uuid.UUID) -> None:
        interview = await self._require_interview(session_id)
        await self.interviews.delete(interview)
        await self.session.commit()
        await self.cache.delete_snapshot(session_id)

    async def stream_start(self, session_id: uuid.UUID) -> AsyncIterator[str]:
        async for event in self._guarded_stream(session_id, self._start_impl):
            yield event

    async def stream_answer(self, session_id: uuid.UUID, answer: str) -> AsyncIterator[str]:
        async def operation(active_session_id: uuid.UUID) -> AsyncIterator[str]:
            async for event in self._answer_impl(active_session_id, answer):
                yield event

        async for event in self._guarded_stream(session_id, operation):
            yield event

    async def stream_finish(self, session_id: uuid.UUID) -> AsyncIterator[str]:
        async for event in self._guarded_stream(session_id, self._finish_impl):
            yield event

    async def _guarded_stream(
        self,
        session_id: uuid.UUID,
        operation: Callable[[uuid.UUID], AsyncIterator[str]],
    ) -> AsyncIterator[str]:
        acquired = False
        try:
            acquired = await self.cache.acquire_lock(session_id)
            if not acquired:
                yield sse_event("error", {"message": "面试正在处理中，请勿重复提交"})
                return
            async for event in operation(session_id):
                yield event
        except AppError as exc:
            await self.session.rollback()
            yield sse_event("error", {"code": exc.code, "message": exc.message})
        except Exception:
            await self.session.rollback()
            logger.exception("Interview stream failed", extra={"session_id": str(session_id)})
            yield sse_event(
                "error",
                {"code": "STREAM_ERROR", "message": "生成失败，请检查模型配置后重试"},
            )
        finally:
            if acquired:
                await self.cache.release_lock(session_id)

    async def _start_impl(self, session_id: uuid.UUID) -> AsyncIterator[str]:
        interview = await self._require_interview(session_id)
        if interview.status != InterviewStatus.CREATED.value:
            raise AppError("该面试已经开始", code="INVALID_STATUS", status_code=409)

        if interview.resume_id:
            yield sse_event("phase", {"name": "retrieve", "message": "正在检索简历相关经历"})
        state = await self._question_state(interview, action="start")
        yield sse_event("phase", {"name": "generate", "message": "正在生成第一道问题"})
        async for event in self._stream_question(interview, state):
            yield event

    async def _answer_impl(self, session_id: uuid.UUID, answer: str) -> AsyncIterator[str]:
        interview = await self._require_interview(session_id)
        if interview.status != InterviewStatus.RUNNING.value or not interview.current_question:
            raise AppError("当前面试不能提交回答", code="INVALID_STATUS", status_code=409)

        answer_message = self.interviews.add_message(
            interview.id,
            role="user",
            content=answer.strip(),
            kind="answer",
            question_index=interview.question_count,
        )
        yield sse_event("phase", {"name": "route", "message": "正在分析回答并准备下一步"})
        state = await self._question_state(
            interview,
            action="answer",
            answer=answer.strip(),
        )
        if state["response_kind"] == "report":
            async for event in self._finalize(interview, state, extra_answer=answer_message):
                yield event
            return

        yield sse_event("phase", {"name": "generate", "message": "正在生成下一道问题"})
        async for event in self._stream_question(interview, state):
            yield event

    async def _finish_impl(self, session_id: uuid.UUID) -> AsyncIterator[str]:
        interview = await self._require_interview(session_id)
        if interview.status != InterviewStatus.RUNNING.value:
            raise AppError("当前面试不能结束", code="INVALID_STATUS", status_code=409)
        state = await self.graph.run(
            self._base_state(
                interview,
                action="finish",
                qa_items=self._qa_text(interview),
            )
        )
        async for event in self._finalize(interview, state, finish_reason="EARLY"):
            yield event

    async def _question_state(
        self,
        interview: InterviewSession,
        *,
        action: str,
        answer: str = "",
    ) -> InterviewGraphState:
        context = await self._retrieve_context(
            interview,
            f"{interview.skill_name} {interview.current_question or ''} {answer[:300]}",
        )
        recent = await self.interviews.recent_questions(interview.skill_id, self.owner_id)
        qa_items = self._qa_text(interview)
        if answer:
            current_pair = (
                f"第 {interview.question_count} 题：{interview.current_question}\n"
                f"候选人回答：{answer}"
            )
            qa_items = (
                current_pair if qa_items == "暂无有效作答" else f"{qa_items}\n\n{current_pair}"
            )
        state = self._base_state(
            interview,
            action=action,
            context=context,
            answer=answer,
            recent_questions="\n".join(f"- {item}" for item in recent) or "暂无",
            history=self._history_text(interview, extra_answer=answer or None),
            qa_items=qa_items,
        )
        return await self.graph.run(state)

    async def _stream_question(
        self,
        interview: InterviewSession,
        state: InterviewGraphState,
    ) -> AsyncIterator[str]:
        question = ""
        generation_started = time.perf_counter()
        first_token_seen = False
        async for token in self.llm.stream_text(
            [
                {"role": "system", "content": state["system_prompt"]},
                {"role": "user", "content": state["user_prompt"]},
            ]
        ):
            if not first_token_seen:
                first_token_seen = True
                if interview.first_token_ms is None:
                    interview.first_token_ms = round(
                        (time.perf_counter() - generation_started) * 1000
                    )
            question += token
            yield sse_event("token", {"content": token, "kind": state["response_kind"]})
        question = self.normalize_question_text(question)
        if not question:
            raise AppError("模型没有生成问题", code="EMPTY_MODEL_RESPONSE", status_code=502)

        next_index = interview.question_count + 1
        self.interviews.add_message(
            interview.id,
            role="assistant",
            content=question,
            kind=state["response_kind"],
            question_index=next_index,
        )
        interview.current_question = question
        interview.question_count = next_index
        interview.status = InterviewStatus.RUNNING.value
        if interview.started_at is None:
            interview.started_at = datetime.now(UTC)
        if state["response_kind"] == "follow_up":
            interview.follow_up_count += 1
        await self.session.commit()
        await self._cache_snapshot(interview)
        yield sse_event(
            "complete",
            {
                "status": interview.status,
                "kind": state["response_kind"],
                "question_count": interview.question_count,
                "target_question_count": interview.target_question_count,
            },
        )

    @staticmethod
    def normalize_question_text(value: str) -> str:
        """Keep model-generated interview questions as plain display text."""
        text = value.strip().replace("**", "").replace("__", "").replace("`", "")
        text = re.sub(r"(?m)^\s{0,3}(?:#{1,6}\s+|[-*]\s+|\d+[.)]\s+)", "", text)
        return text.strip()

    async def _finalize(
        self,
        interview: InterviewSession,
        state: InterviewGraphState,
        *,
        extra_answer: InterviewMessage | None = None,
        finish_reason: str = "COMPLETED",
    ) -> AsyncIterator[str]:
        yield sse_event("phase", {"name": "report", "message": "正在统一生成逐题评价和总结"})
        report_started = time.perf_counter()
        result = await self.llm.complete_json(
            [
                {"role": "system", "content": state["system_prompt"]},
                {"role": "user", "content": state["user_prompt"]},
            ],
            temperature=0.2,
        )
        interview.report_generation_ms = round((time.perf_counter() - report_started) * 1000)
        pairs = self._question_answer_pairs(interview, extra_answer=extra_answer)
        parsed = self._normalize_report(result, pairs)
        report = InterviewReport(
            session_id=interview.id,
            overall_score=parsed["overall_score"],
            summary=parsed["summary"],
            strengths=parsed["strengths"],
            weaknesses=parsed["weaknesses"],
            suggestions=parsed["suggestions"],
            dimensions=parsed["dimensions"],
            markdown=self._report_markdown(interview, parsed),
        )
        self.interviews.add_report(report)
        reviews_by_index = {int(item["question_index"]): item for item in parsed["questions"]}
        for _, answer_message in pairs:
            index = answer_message.question_index or 0
            review = reviews_by_index.get(index)
            if not review:
                continue
            answer_message.score = review["score"]
            answer_message.evaluation = {
                "evaluation": review["evaluation"],
                "strengths": review["strengths"],
                "improvements": review["improvements"],
            }
            answer_message.reference_answer = review["reference_answer"]
        interview.status = InterviewStatus.FINISHED.value
        interview.current_question = None
        interview.latest_evaluation = None
        interview.completed_at = datetime.now(UTC)
        interview.finish_reason = finish_reason
        await self.session.commit()
        await self._cache_snapshot(interview)
        yield sse_event(
            "complete",
            {
                "status": interview.status,
                "kind": "report",
                "report_id": str(report.id),
                "overall_score": report.overall_score,
            },
        )

    async def _retrieve_context(self, interview: InterviewSession, query: str) -> str:
        if interview.resume_id is None:
            return "未选择简历，请基于所选方向和难度出题。"
        embedding = (await self.llm.embed([query]))[0]
        chunks = await self.resumes.search_chunks(
            interview.resume_id,
            self.owner_id,
            embedding,
            self.settings.retrieval_top_k,
        )
        return "\n\n".join(f"[简历片段 {index + 1}] {chunk}" for index, chunk in enumerate(chunks))

    def _base_state(
        self,
        interview: InterviewSession,
        *,
        action: str,
        context: str = "",
        history: str = "",
        answer: str = "",
        recent_questions: str = "",
        qa_items: str = "",
    ) -> InterviewGraphState:
        skill = get_skill(interview.skill_id)
        role = interview.target_role_snapshot or {}
        role_skills = [str(value) for value in role.get("skills", [])]
        focus_areas = list(skill.focus_areas) if skill else [interview.skill_name]
        focus_areas.extend(value for value in role_skills if value not in focus_areas)
        role_context = (
            f"岗位名称：{role.get('title')}\n"
            f"岗位职责：{role.get('responsibilities')}\n"
            f"核心技能：{'、'.join(role_skills)}"
            if role
            else "未指定目标岗位，按技术方向进行通用面试。"
        )
        return InterviewGraphState(
            action=action,  # type: ignore[typeddict-item]
            skill_name=interview.skill_name,
            difficulty=interview.difficulty,
            focus_areas="、".join(focus_areas),
            role_context=role_context,
            interview_round=interview.interview_round,
            pressure_instruction=(
                "压力面试：对空泛回答追问依据、数据和失败场景"
                if interview.pressure_mode
                else "正常面试：保持专业、清晰和循序渐进"
            ),
            context=context,
            history=history or self._history_text(interview),
            recent_questions=recent_questions,
            current_question=interview.current_question or "",
            answer=answer,
            question_count=interview.question_count,
            target_question_count=interview.target_question_count,
            follow_up_count=interview.follow_up_count,
            qa_items=qa_items,
            practice_instruction=(
                "；".join(interview.practice_focus)
                if interview.mode == InterviewMode.FOCUSED.value and interview.practice_focus
                else "无专项要求"
            ),
        )

    @staticmethod
    def _history_text(interview: InterviewSession, *, extra_answer: str | None = None) -> str:
        role_names = {"assistant": "面试官", "user": "候选人"}
        lines = [
            f"{role_names.get(message.role, message.role)}：{message.content}"
            for message in interview.messages[-20:]
        ]
        if extra_answer:
            lines.append(f"候选人：{extra_answer}")
        return "\n".join(lines) or "暂无对话"

    @classmethod
    def _qa_text(cls, interview: InterviewSession) -> str:
        pairs = cls._question_answer_pairs(interview)
        return (
            "\n\n".join(
                f"第 {question.question_index} 题：{question.content}\n候选人回答：{answer.content}"
                for question, answer in pairs
            )
            or "暂无有效作答"
        )

    @staticmethod
    def _question_answer_pairs(
        interview: InterviewSession,
        *,
        extra_answer: InterviewMessage | None = None,
    ) -> list[tuple[InterviewMessage, InterviewMessage]]:
        questions = {
            message.question_index: message
            for message in interview.messages
            if message.role == "assistant" and message.question_index is not None
        }
        answers = [message for message in interview.messages if message.role == "user"]
        if extra_answer is not None:
            answers.append(extra_answer)
        return [
            (questions[answer.question_index], answer)
            for answer in answers
            if answer.question_index in questions
        ]

    @classmethod
    def build_question_reviews(
        cls,
        interview: InterviewSession,
    ) -> list[QuestionReviewResponse]:
        reviews = []
        for question, answer in cls._question_answer_pairs(interview):
            evaluation = answer.evaluation or {}
            reviews.append(
                QuestionReviewResponse(
                    question_index=answer.question_index or 0,
                    question=question.content,
                    answer=answer.content,
                    kind=question.kind,
                    score=answer.score,
                    evaluation=evaluation.get("evaluation"),
                    strengths=evaluation.get("strengths", []),
                    improvements=evaluation.get("improvements", []),
                    reference_answer=answer.reference_answer,
                )
            )
        return reviews

    @staticmethod
    def _normalize_report(
        result: dict[str, Any],
        pairs: list[tuple[InterviewMessage, InterviewMessage]],
    ) -> dict[str, Any]:
        raw_questions = result.get("questions", [])
        by_index = {
            int(item.get("question_index", 0)): item
            for item in raw_questions
            if isinstance(item, dict) and str(item.get("question_index", "")).isdigit()
        }
        questions = []
        for question, _ in pairs:
            index = question.question_index or 0
            item = by_index.get(index, {})
            questions.append(
                {
                    "question_index": index,
                    "score": max(0, min(100, int(item.get("score", 0)))),
                    "evaluation": str(
                        item.get(
                            "evaluation",
                            "回答信息不足，建议补充关键原理和实践细节。",
                        )
                    ),
                    "strengths": [str(value) for value in item.get("strengths", [])][:4],
                    "improvements": [str(value) for value in item.get("improvements", [])][:4],
                    "reference_answer": str(
                        item.get(
                            "reference_answer",
                            "请围绕概念、原理、实践步骤和结果进行结构化回答。",
                        )
                    ),
                }
            )
        fallback_score = (
            round(sum(item["score"] for item in questions) / len(questions)) if questions else 0
        )

        def string_list(key: str, fallback: list[str]) -> list[str]:
            values = result.get(key, [])
            cleaned = [str(value) for value in values if str(value).strip()][:5]
            return cleaned or fallback

        raw_dimensions = result.get("dimensions", {})
        dimensions = {}
        if isinstance(raw_dimensions, dict):
            for name in ABILITY_DIMENSIONS:
                try:
                    dimensions[name] = max(0, min(100, int(raw_dimensions[name])))
                except (KeyError, TypeError, ValueError):
                    continue
        return {
            "overall_score": max(0, min(100, int(result.get("overall_score", fallback_score)))),
            "summary": str(result.get("summary", "本次模拟面试已完成，请结合逐题评价复盘。")),
            "strengths": string_list("strengths", ["完成了本次模拟面试"]),
            "weaknesses": string_list("weaknesses", ["需要补充技术原理和项目证据"]),
            "suggestions": string_list("suggestions", ["根据逐题评价整理结构化答案"]),
            "dimensions": dimensions,
            "questions": questions,
        }

    @staticmethod
    def _report_markdown(interview: InterviewSession, parsed: dict[str, Any]) -> str:
        def bullets(items: list[str]) -> str:
            return "\n".join(f"- {item}" for item in items)

        return (
            f"# {interview.position}模拟面试报告\n\n"
            f"## 综合得分\n{parsed['overall_score']}\n\n"
            f"## 总结\n{parsed['summary']}\n\n"
            f"## 优势\n{bullets(parsed['strengths'])}\n\n"
            f"## 待提升\n{bullets(parsed['weaknesses'])}\n\n"
            f"## 行动建议\n{bullets(parsed['suggestions'])}\n\n"
            f"## 能力维度\n"
            + "\n".join(f"- {name}: {score}" for name, score in parsed["dimensions"].items())
        )

    @staticmethod
    def _role_snapshot(role) -> dict[str, Any]:  # type: ignore[no-untyped-def]
        return {
            "id": str(role.id),
            "title": role.title,
            "skill_id": role.skill_id,
            "summary": role.summary,
            "responsibilities": role.responsibilities,
            "skills": list(role.skills),
            "is_custom": role.owner_id is not None,
        }

    @staticmethod
    def _duration_minutes(interview: InterviewSession) -> int | None:
        if interview.started_at is None:
            return None
        end = interview.completed_at or datetime.now(UTC)
        return max(1, round((end - interview.started_at).total_seconds() / 60))

    async def _require_interview(self, session_id: uuid.UUID) -> InterviewSession:
        interview = await self.interviews.get_detail(session_id, self.owner_id)
        if interview is None:
            raise NotFoundError("面试记录不存在")
        return interview

    async def _cache_snapshot(self, interview: InterviewSession) -> None:
        await self.cache.save_snapshot(
            interview.id,
            {
                "id": interview.id,
                "status": interview.status,
                "skill_id": interview.skill_id,
                "skill_name": interview.skill_name,
                "difficulty": interview.difficulty,
                "position": interview.position,
                "interview_round": interview.interview_round,
                "pressure_mode": interview.pressure_mode,
                "first_token_ms": interview.first_token_ms,
                "report_generation_ms": interview.report_generation_ms,
                "finish_reason": interview.finish_reason,
                "current_question": interview.current_question,
                "question_count": interview.question_count,
                "target_question_count": interview.target_question_count,
                "follow_up_count": interview.follow_up_count,
                "mode": interview.mode,
                "practice_focus": interview.practice_focus,
            },
        )
