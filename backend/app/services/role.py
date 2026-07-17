from __future__ import annotations

import uuid

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, NotFoundError
from app.llm.client import LLMClient
from app.models.role import TargetRole
from app.repositories.resume import ResumeRepository
from app.repositories.role import RoleRepository
from app.schemas.role import RoleCreateRequest, RoleRecommendationResponse, RoleResponse
from app.skills import get_skill


class RoleService:
    def __init__(self, session: AsyncSession, llm: LLMClient, owner_id: uuid.UUID) -> None:
        self.session = session
        self.llm = llm
        self.owner_id = owner_id
        self.roles = RoleRepository(session)
        self.resumes = ResumeRepository(session)

    async def list(self) -> list[RoleResponse]:
        return [self.to_response(role) for role in await self.roles.list_accessible(self.owner_id)]

    async def create(self, payload: RoleCreateRequest) -> RoleResponse:
        if get_skill(payload.skill_id) is None:
            raise AppError("技术方向不存在", code="INVALID_SKILL", status_code=422)
        role = TargetRole(owner_id=self.owner_id, **payload.model_dump())
        self.roles.add(role)
        await self.session.commit()
        await self.session.refresh(role)
        return self.to_response(role)

    async def update(self, role_id: uuid.UUID, payload: RoleCreateRequest) -> RoleResponse:
        role = await self.roles.get_owned(role_id, self.owner_id)
        if role is None:
            raise NotFoundError("自定义岗位不存在")
        if get_skill(payload.skill_id) is None:
            raise AppError("技术方向不存在", code="INVALID_SKILL", status_code=422)
        for key, value in payload.model_dump().items():
            setattr(role, key, value)
        await self.session.commit()
        await self.session.refresh(role)
        return self.to_response(role)

    async def delete(self, role_id: uuid.UUID) -> None:
        role = await self.roles.get_owned(role_id, self.owner_id)
        if role is None:
            raise NotFoundError("自定义岗位不存在")
        await self.roles.delete(role)
        await self.session.commit()

    async def recommendations(
        self, resume_id: uuid.UUID, limit: int = 3
    ) -> list[RoleRecommendationResponse]:
        resume = await self.resumes.get_for_owner(resume_id, self.owner_id)
        if resume is None:
            raise NotFoundError("简历不存在")
        roles = await self.roles.list_accessible(self.owner_id)
        if not roles:
            return []
        role_texts = [
            f"{role.title}\n{role.summary}\n{role.responsibilities}\n{' '.join(role.skills)}"
            for role in roles
        ]
        vectors = await self.llm.embed([resume.content[:6000], *role_texts])
        resume_vector = np.asarray(vectors[0], dtype=np.float32)
        role_vectors = np.asarray(vectors[1:], dtype=np.float32)
        denominator = np.linalg.norm(role_vectors, axis=1) * np.linalg.norm(resume_vector)
        scores = np.divide(
            role_vectors @ resume_vector,
            denominator,
            out=np.zeros(len(roles), dtype=np.float32),
            where=denominator > 0,
        )
        ranked = sorted(
            zip(roles, scores, strict=True),
            key=lambda item: float(item[1]),
            reverse=True,
        )
        content = resume.content.lower()
        return [
            RoleRecommendationResponse(
                role=self.to_response(role),
                evidence=self._evidence(role, content),
            )
            for role, _score in ranked[:limit]
        ]

    @staticmethod
    def _evidence(role: TargetRole, resume_content: str) -> list[str]:
        matched = [skill for skill in role.skills if skill.lower() in resume_content]
        if matched:
            return [f"简历中出现 {skill}" for skill in matched[:3]]
        return [
            "岗位职责与简历经历具有语义相关性",
            *[f"岗位重点：{skill}" for skill in role.skills[:2]],
        ]

    @staticmethod
    def to_response(role: TargetRole) -> RoleResponse:
        return RoleResponse(
            id=role.id,
            title=role.title,
            skill_id=role.skill_id,
            summary=role.summary,
            responsibilities=role.responsibilities,
            skills=list(role.skills),
            is_custom=role.owner_id is not None,
            created_at=role.created_at,
            updated_at=role.updated_at,
        )
