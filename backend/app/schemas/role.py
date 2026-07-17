import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class RoleCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=80)
    skill_id: str = Field(min_length=2, max_length=40)
    summary: str = Field(min_length=4, max_length=255)
    responsibilities: str = Field(min_length=10, max_length=1500)
    skills: list[str] = Field(min_length=1, max_length=8)

    @field_validator("title", "summary", "responsibilities")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("skills")
    @classmethod
    def normalize_skills(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(value.strip() for value in values if value.strip()))
        if not cleaned or any(len(value) > 30 for value in cleaned):
            raise ValueError("技能标签为1到8项，每项不超过30个字符")
        return cleaned


class RoleResponse(BaseModel):
    id: uuid.UUID
    title: str
    skill_id: str
    summary: str
    responsibilities: str
    skills: list[str]
    is_custom: bool
    created_at: datetime
    updated_at: datetime


class RoleRecommendationResponse(BaseModel):
    role: RoleResponse
    evidence: list[str]
