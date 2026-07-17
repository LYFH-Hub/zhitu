import uuid

from sqlalchemy import delete, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.interview import InterviewStatus
from app.models.feedback import InterviewFeedback, QuestionFeedback
from app.models.interview import InterviewMessage, InterviewReport, InterviewSession
from app.repositories.base import BaseRepository


class InterviewRepository(BaseRepository[InterviewSession]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, InterviewSession)

    async def get_detail(
        self, session_id: uuid.UUID, owner_id: uuid.UUID
    ) -> InterviewSession | None:
        statement = (
            select(InterviewSession)
            .where(InterviewSession.id == session_id, InterviewSession.owner_id == owner_id)
            .options(
                selectinload(InterviewSession.messages),
                selectinload(InterviewSession.report),
            )
        )
        return await self.session.scalar(statement)

    async def list_interviews(
        self,
        *,
        owner_id: uuid.UUID,
        query: str = "",
        status: str | None = None,
        skill_id: str | None = None,
        limit: int = 100,
    ) -> list[InterviewSession]:
        statement = (
            select(InterviewSession)
            .options(selectinload(InterviewSession.report))
            .order_by(desc(InterviewSession.created_at))
            .limit(limit)
            .where(InterviewSession.owner_id == owner_id)
        )
        if query.strip():
            keyword = f"%{query.strip()}%"
            statement = statement.where(
                or_(
                    InterviewSession.position.ilike(keyword),
                    InterviewSession.skill_name.ilike(keyword),
                    InterviewSession.resume_filename.ilike(keyword),
                )
            )
        if status:
            statement = statement.where(InterviewSession.status == status)
        if skill_id:
            statement = statement.where(InterviewSession.skill_id == skill_id)
        return list((await self.session.scalars(statement)).all())

    async def stats(self, owner_id: uuid.UUID) -> tuple[int, int, int, int]:
        total = (
            await self.session.scalar(
                select(func.count(InterviewSession.id)).where(InterviewSession.owner_id == owner_id)
            )
            or 0
        )
        completed = (
            await self.session.scalar(
                select(func.count(InterviewSession.id)).where(
                    InterviewSession.status == InterviewStatus.FINISHED.value,
                    InterviewSession.owner_id == owner_id,
                )
            )
            or 0
        )
        in_progress = total - completed
        average = (
            await self.session.scalar(
                select(func.avg(InterviewReport.overall_score))
                .join(InterviewSession, InterviewSession.id == InterviewReport.session_id)
                .where(InterviewSession.owner_id == owner_id)
            )
            or 0
        )
        return int(total), int(completed), int(in_progress), round(float(average))

    async def operational_stats(self, owner_id: uuid.UUID) -> tuple[int, int, int, float, int, int]:
        started = (
            await self.session.scalar(
                select(func.count(InterviewSession.id)).where(
                    InterviewSession.owner_id == owner_id,
                    InterviewSession.status != InterviewStatus.CREATED.value,
                )
            )
            or 0
        )
        average_duration = (
            await self.session.scalar(
                select(
                    func.avg(
                        func.extract(
                            "epoch", InterviewSession.completed_at - InterviewSession.started_at
                        )
                        / 60
                    )
                ).where(
                    InterviewSession.owner_id == owner_id,
                    InterviewSession.started_at.is_not(None),
                    InterviewSession.completed_at.is_not(None),
                )
            )
            or 0
        )
        p95_first_token = (
            await self.session.scalar(
                select(
                    func.percentile_cont(0.95).within_group(InterviewSession.first_token_ms)
                ).where(
                    InterviewSession.owner_id == owner_id,
                    InterviewSession.first_token_ms.is_not(None),
                )
            )
            or 0
        )
        average_rating = (
            await self.session.scalar(
                select(func.avg(InterviewFeedback.rating)).where(
                    InterviewFeedback.owner_id == owner_id
                )
            )
            or 0
        )
        question_feedback_count = (
            await self.session.scalar(
                select(func.count(QuestionFeedback.id)).where(QuestionFeedback.owner_id == owner_id)
            )
            or 0
        )
        interview_feedback_count = (
            await self.session.scalar(
                select(func.count(InterviewFeedback.id)).where(
                    InterviewFeedback.owner_id == owner_id
                )
            )
            or 0
        )
        return (
            int(started),
            round(float(average_duration)),
            round(float(p95_first_token)),
            round(float(average_rating) * 10) / 10,
            int(question_feedback_count),
            int(interview_feedback_count),
        )

    async def recent_questions(
        self, skill_id: str, owner_id: uuid.UUID, limit: int = 24
    ) -> list[str]:
        statement = (
            select(InterviewMessage.content)
            .join(InterviewSession, InterviewSession.id == InterviewMessage.session_id)
            .where(
                InterviewSession.skill_id == skill_id,
                InterviewSession.owner_id == owner_id,
                InterviewMessage.role == "assistant",
                InterviewMessage.kind.in_(["question", "follow_up"]),
            )
            .order_by(InterviewMessage.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(statement)).all())

    async def completed_for_analytics(self, owner_id: uuid.UUID) -> list[InterviewSession]:
        statement = (
            select(InterviewSession)
            .where(
                InterviewSession.status == InterviewStatus.FINISHED.value,
                InterviewSession.owner_id == owner_id,
            )
            .options(
                selectinload(InterviewSession.report),
                selectinload(InterviewSession.messages),
            )
            .order_by(InterviewSession.created_at)
        )
        return list((await self.session.scalars(statement)).all())

    def add_message(
        self,
        session_id: uuid.UUID,
        *,
        role: str,
        content: str,
        kind: str = "message",
        question_index: int | None = None,
    ) -> InterviewMessage:
        message = InterviewMessage(
            session_id=session_id,
            role=role,
            content=content,
            kind=kind,
            question_index=question_index,
        )
        self.session.add(message)
        return message

    def add_report(self, report: InterviewReport) -> InterviewReport:
        self.session.add(report)
        return report

    async def get_report(
        self, session_id: uuid.UUID, owner_id: uuid.UUID
    ) -> InterviewReport | None:
        return await self.session.scalar(
            select(InterviewReport)
            .join(InterviewSession, InterviewSession.id == InterviewReport.session_id)
            .where(
                InterviewReport.session_id == session_id,
                InterviewSession.owner_id == owner_id,
            )
        )

    async def reset(self, interview: InterviewSession) -> None:
        await self.session.execute(
            delete(InterviewMessage).where(InterviewMessage.session_id == interview.id)
        )
        await self.session.execute(
            delete(InterviewReport).where(InterviewReport.session_id == interview.id)
        )

    async def delete(self, interview: InterviewSession) -> None:
        await self.session.delete(interview)
