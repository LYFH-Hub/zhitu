import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, NotFoundError
from app.domain.interview import InterviewStatus
from app.models.feedback import InterviewFeedback, QuestionFeedback
from app.repositories.feedback import FeedbackRepository
from app.repositories.interview import InterviewRepository
from app.schemas.feedback import (
    FeedbackBundleResponse,
    InterviewFeedbackRequest,
    InterviewFeedbackResponse,
    QuestionFeedbackRequest,
    QuestionFeedbackResponse,
)


class FeedbackService:
    def __init__(self, session: AsyncSession, owner_id: uuid.UUID) -> None:
        self.session = session
        self.owner_id = owner_id
        self.feedback = FeedbackRepository(session)
        self.interviews = InterviewRepository(session)

    async def get(self, session_id: uuid.UUID) -> FeedbackBundleResponse:
        await self._require_interview(session_id)
        interview_feedback = await self.feedback.get_interview(self.owner_id, session_id)
        question_feedback = await self.feedback.list_questions(self.owner_id, session_id)
        return FeedbackBundleResponse(
            interview=(
                InterviewFeedbackResponse.model_validate(interview_feedback)
                if interview_feedback
                else None
            ),
            questions=[QuestionFeedbackResponse.model_validate(item) for item in question_feedback],
        )

    async def save_question(
        self,
        session_id: uuid.UUID,
        message_id: uuid.UUID,
        payload: QuestionFeedbackRequest,
    ) -> QuestionFeedbackResponse:
        interview = await self._require_interview(session_id)
        message = next(
            (
                item
                for item in interview.messages
                if item.id == message_id and item.role == "assistant"
            ),
            None,
        )
        if message is None:
            raise NotFoundError("面试题目不存在")
        item = await self.feedback.get_question(self.owner_id, message_id)
        if item is None:
            item = QuestionFeedback(
                owner_id=self.owner_id,
                session_id=session_id,
                message_id=message_id,
                issue_type=payload.issue_type.value,
                comment=payload.comment.strip() if payload.comment else None,
            )
            self.feedback.add(item)
        else:
            item.issue_type = payload.issue_type.value
            item.comment = payload.comment.strip() if payload.comment else None
        await self.session.commit()
        await self.session.refresh(item)
        return QuestionFeedbackResponse.model_validate(item)

    async def save_interview(
        self,
        session_id: uuid.UUID,
        payload: InterviewFeedbackRequest,
    ) -> InterviewFeedbackResponse:
        interview = await self._require_interview(session_id)
        if interview.status != InterviewStatus.FINISHED.value:
            raise AppError(
                "面试完成后才能提交整体评价", code="INTERVIEW_NOT_FINISHED", status_code=409
            )
        item = await self.feedback.get_interview(self.owner_id, session_id)
        if item is None:
            item = InterviewFeedback(
                owner_id=self.owner_id,
                session_id=session_id,
                rating=payload.rating,
                comment=payload.comment.strip() if payload.comment else None,
            )
            self.feedback.add(item)
        else:
            item.rating = payload.rating
            item.comment = payload.comment.strip() if payload.comment else None
        await self.session.commit()
        await self.session.refresh(item)
        return InterviewFeedbackResponse.model_validate(item)

    async def _require_interview(self, session_id: uuid.UUID):  # type: ignore[no-untyped-def]
        interview = await self.interviews.get_detail(session_id, self.owner_id)
        if interview is None:
            raise NotFoundError("面试记录不存在")
        return interview
