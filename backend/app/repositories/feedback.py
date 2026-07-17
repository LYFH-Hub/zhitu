import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import InterviewFeedback, QuestionFeedback


class FeedbackRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_question(
        self, owner_id: uuid.UUID, message_id: uuid.UUID
    ) -> QuestionFeedback | None:
        return await self.session.scalar(
            select(QuestionFeedback).where(
                QuestionFeedback.owner_id == owner_id,
                QuestionFeedback.message_id == message_id,
            )
        )

    async def list_questions(
        self, owner_id: uuid.UUID, session_id: uuid.UUID
    ) -> list[QuestionFeedback]:
        statement = (
            select(QuestionFeedback)
            .where(
                QuestionFeedback.owner_id == owner_id,
                QuestionFeedback.session_id == session_id,
            )
            .order_by(QuestionFeedback.created_at)
        )
        return list((await self.session.scalars(statement)).all())

    async def get_interview(
        self, owner_id: uuid.UUID, session_id: uuid.UUID
    ) -> InterviewFeedback | None:
        return await self.session.scalar(
            select(InterviewFeedback).where(
                InterviewFeedback.owner_id == owner_id,
                InterviewFeedback.session_id == session_id,
            )
        )

    def add(self, feedback: QuestionFeedback | InterviewFeedback) -> None:
        self.session.add(feedback)
