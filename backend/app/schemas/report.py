import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.interview import QuestionReviewResponse


class ReportResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    overall_score: int
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    dimensions: dict[str, int]
    markdown: str
    created_at: datetime
    question_reviews: list[QuestionReviewResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
