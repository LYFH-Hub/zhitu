import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.interview import QuestionFeedbackIssue


class QuestionFeedbackRequest(BaseModel):
    issue_type: QuestionFeedbackIssue
    comment: str | None = Field(default=None, max_length=500)


class InterviewFeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class QuestionFeedbackResponse(BaseModel):
    id: uuid.UUID
    message_id: uuid.UUID
    issue_type: str
    comment: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InterviewFeedbackResponse(BaseModel):
    id: uuid.UUID
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FeedbackBundleResponse(BaseModel):
    interview: InterviewFeedbackResponse | None
    questions: list[QuestionFeedbackResponse]
