import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.interview import InterviewSession
from app.models.resume import Resume, ResumeChunk, ResumeProcessingJob
from app.repositories.base import BaseRepository


class ResumeRepository(BaseRepository[Resume]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Resume)

    async def get_for_owner(self, resume_id: uuid.UUID, owner_id: uuid.UUID) -> Resume | None:
        return await self.session.scalar(
            select(Resume).where(Resume.id == resume_id, Resume.owner_id == owner_id)
        )

    async def get_with_chunks(self, resume_id: uuid.UUID, owner_id: uuid.UUID) -> Resume | None:
        statement = (
            select(Resume)
            .where(Resume.id == resume_id, Resume.owner_id == owner_id)
            .options(selectinload(Resume.chunks))
        )
        return await self.session.scalar(statement)

    async def list_with_counts(
        self, owner_id: uuid.UUID, query: str = ""
    ) -> list[tuple[Resume, int, int]]:
        chunk_count = func.count(func.distinct(ResumeChunk.id))
        interview_count = func.count(func.distinct(InterviewSession.id))
        statement = (
            select(Resume, chunk_count, interview_count)
            .outerjoin(ResumeChunk, ResumeChunk.resume_id == Resume.id)
            .outerjoin(InterviewSession, InterviewSession.resume_id == Resume.id)
            .group_by(Resume.id)
            .where(Resume.owner_id == owner_id)
            .order_by(Resume.created_at.desc())
        )
        if query.strip():
            keyword = f"%{query.strip()}%"
            statement = statement.where(
                or_(Resume.filename.ilike(keyword), Resume.content.ilike(keyword))
            )
        rows = (await self.session.execute(statement)).all()
        return [(row[0], int(row[1]), int(row[2])) for row in rows]

    async def list_linked_interviews(
        self, resume_id: uuid.UUID, owner_id: uuid.UUID
    ) -> list[InterviewSession]:
        statement = (
            select(InterviewSession)
            .where(
                InterviewSession.resume_id == resume_id,
                InterviewSession.owner_id == owner_id,
            )
            .options(selectinload(InterviewSession.report))
            .order_by(InterviewSession.created_at.desc())
        )
        return list((await self.session.scalars(statement)).all())

    async def search_chunks(
        self,
        resume_id: uuid.UUID,
        owner_id: uuid.UUID,
        query_embedding: list[float],
        limit: int,
    ) -> list[str]:
        distance = ResumeChunk.embedding.cosine_distance(query_embedding)
        statement = (
            select(ResumeChunk.content)
            .join(Resume, Resume.id == ResumeChunk.resume_id)
            .where(ResumeChunk.resume_id == resume_id, Resume.owner_id == owner_id)
            .order_by(distance)
            .limit(limit)
        )
        return list((await self.session.scalars(statement)).all())

    async def delete(self, resume: Resume) -> None:
        await self.session.delete(resume)

    async def get_job(self, job_id: uuid.UUID, owner_id: uuid.UUID) -> ResumeProcessingJob | None:
        return await self.session.scalar(
            select(ResumeProcessingJob).where(
                ResumeProcessingJob.id == job_id,
                ResumeProcessingJob.owner_id == owner_id,
            )
        )

    async def get_job_unscoped(self, job_id: uuid.UUID) -> ResumeProcessingJob | None:
        return await self.session.get(ResumeProcessingJob, job_id)
