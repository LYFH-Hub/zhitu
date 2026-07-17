import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.interview import (
    DEFAULT_QUESTION_COUNT,
    QUESTION_COUNT_OPTIONS,
    DifficultyType,
    InterviewRound,
)


class SkillOption(BaseModel):
    id: str
    name: str
    description: str
    focus_areas: list[str]


class InterviewOptionsResponse(BaseModel):
    skills: list[SkillOption]
    difficulties: list[str]
    question_counts: list[int]
    interview_rounds: list[str]


class InterviewCreateRequest(BaseModel):
    resume_id: uuid.UUID | None = None
    target_role_id: uuid.UUID | None = None
    skill_id: str
    difficulty: DifficultyType = DifficultyType.INTERN
    question_count: int = DEFAULT_QUESTION_COUNT
    interview_round: InterviewRound = InterviewRound.TECH_FIRST
    pressure_mode: bool = False

    @field_validator("question_count")
    @classmethod
    def validate_question_count(cls, value: int) -> int:
        if value not in QUESTION_COUNT_OPTIONS:
            raise ValueError("题目数量只能选择 8、10、12、14、16")
        return value


class InterviewCreateResponse(BaseModel):
    id: uuid.UUID
    source_session_id: uuid.UUID | None
    resume_id: uuid.UUID | None
    resume_filename: str | None
    target_role_id: uuid.UUID | None
    target_role_snapshot: dict[str, Any] | None
    skill_id: str
    skill_name: str
    position: str
    difficulty: str
    interview_round: str
    pressure_mode: bool
    target_question_count: int
    mode: str
    practice_focus: list[str]
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=5000)


class InterviewMessageResponse(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    kind: str
    score: int | None
    question_index: int | None
    evaluation: dict[str, Any] | None
    reference_answer: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QuestionReviewResponse(BaseModel):
    question_index: int
    question: str
    answer: str
    kind: str
    score: int | None = None
    evaluation: str | None = None
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    reference_answer: str | None = None


class InterviewDetailResponse(BaseModel):
    id: uuid.UUID
    source_session_id: uuid.UUID | None
    resume_id: uuid.UUID | None
    resume_filename: str | None
    target_role_id: uuid.UUID | None
    target_role_snapshot: dict[str, Any] | None
    skill_id: str
    skill_name: str
    position: str
    difficulty: str
    interview_round: str
    pressure_mode: bool
    status: str
    current_question: str | None
    question_count: int
    target_question_count: int
    mode: str
    practice_focus: list[str]
    follow_up_count: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    duration_minutes: int | None = None
    first_token_ms: int | None
    report_generation_ms: int | None
    finish_reason: str | None
    messages: list[InterviewMessageResponse]
    question_reviews: list[QuestionReviewResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class InterviewListItemResponse(BaseModel):
    id: uuid.UUID
    source_session_id: uuid.UUID | None
    resume_id: uuid.UUID | None
    resume_filename: str | None
    target_role_id: uuid.UUID | None
    target_role_snapshot: dict[str, Any] | None
    skill_id: str
    skill_name: str
    position: str
    difficulty: str
    interview_round: str
    pressure_mode: bool
    status: str
    question_count: int
    target_question_count: int
    mode: str
    overall_score: int | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    duration_minutes: int | None = None
    first_token_ms: int | None
    report_generation_ms: int | None
    finish_reason: str | None

    model_config = ConfigDict(from_attributes=True)


class InterviewStatsResponse(BaseModel):
    total: int
    completed: int
    in_progress: int
    average_score: int
    started: int
    completion_rate: int
    average_duration_minutes: int
    p95_first_token_ms: int
    average_feedback_rating: float
    question_feedback_count: int
    interview_feedback_count: int


class SkillAnalyticsResponse(BaseModel):
    skill_id: str
    skill_name: str
    sessions: int
    average_score: int
    latest_score: int


class ScoreTrendResponse(BaseModel):
    session_id: uuid.UUID
    skill_name: str
    mode: str
    score: int
    created_at: datetime


class WeakPointResponse(BaseModel):
    text: str
    count: int


class DimensionAverageResponse(BaseModel):
    name: str
    average_score: int


class InterviewAnalyticsResponse(BaseModel):
    skill_stats: list[SkillAnalyticsResponse]
    score_trend: list[ScoreTrendResponse]
    weak_points: list[WeakPointResponse]
    focused_sessions: int
    average_improvement: int | None
    dimension_averages: list[DimensionAverageResponse]
