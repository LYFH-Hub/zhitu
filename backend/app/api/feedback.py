import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.feedback import (
    FeedbackBundleResponse,
    InterviewFeedbackRequest,
    InterviewFeedbackResponse,
    QuestionFeedbackRequest,
    QuestionFeedbackResponse,
)
from app.services.feedback import FeedbackService

router = APIRouter(prefix="/interviews", tags=["feedback"])


def get_service(
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FeedbackService:
    return FeedbackService(session, user.id)


@router.get("/{session_id}/feedback", response_model=FeedbackBundleResponse)
async def get_feedback(
    session_id: uuid.UUID,
    service: FeedbackService = Depends(get_service),
) -> FeedbackBundleResponse:
    return await service.get(session_id)


@router.post(
    "/{session_id}/questions/{message_id}/feedback",
    response_model=QuestionFeedbackResponse,
)
async def save_question_feedback(
    session_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: QuestionFeedbackRequest,
    service: FeedbackService = Depends(get_service),
) -> QuestionFeedbackResponse:
    return await service.save_question(session_id, message_id, payload)


@router.post("/{session_id}/feedback", response_model=InterviewFeedbackResponse)
async def save_interview_feedback(
    session_id: uuid.UUID,
    payload: InterviewFeedbackRequest,
    service: FeedbackService = Depends(get_service),
) -> InterviewFeedbackResponse:
    return await service.save_interview(session_id, payload)
