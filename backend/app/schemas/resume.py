import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ResumeUploadResponse(BaseModel):
    job_id: uuid.UUID
    filename: str
    status: str
    progress: int
    message: str
    created_at: datetime


class ResumeJobResponse(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    progress: int
    message: str
    error: str | None
    attempts: int
    resume_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ResumeListItemResponse(BaseModel):
    id: uuid.UUID
    filename: str
    parser: str
    chunk_count: int
    interview_count: int
    preview: str
    created_at: datetime


class ResumeInterviewLinkResponse(BaseModel):
    id: uuid.UUID
    skill_name: str
    difficulty: str
    status: str
    overall_score: int | None
    created_at: datetime


class ResumeDetailResponse(BaseModel):
    id: uuid.UUID
    filename: str
    parser: str
    content: str
    chunk_count: int
    created_at: datetime
    interviews: list[ResumeInterviewLinkResponse] = Field(default_factory=list)
