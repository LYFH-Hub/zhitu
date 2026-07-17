import asyncio
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError, ResumeParseError
from app.llm.client import LLMClient
from app.models.resume import Resume, ResumeChunk, ResumeProcessingJob
from app.rag.parser import parse_resume_pdf
from app.rag.splitter import split_resume
from app.repositories.resume import ResumeRepository
from app.schemas.resume import (
    ResumeDetailResponse,
    ResumeInterviewLinkResponse,
    ResumeJobResponse,
    ResumeListItemResponse,
    ResumeUploadResponse,
)


class ResumeService:
    def __init__(
        self,
        session: AsyncSession,
        llm: LLMClient,
        owner_id: uuid.UUID,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.llm = llm
        self.owner_id = owner_id
        self.settings = settings or get_settings()
        self.repository = ResumeRepository(session)

    async def upload(self, file: UploadFile) -> ResumeUploadResponse:
        filename = Path(file.filename or "resume.pdf").name
        if not filename.lower().endswith(".pdf"):
            raise ResumeParseError("目前仅支持 PDF 简历")
        data = await file.read(self.settings.max_resume_size_mb * 1024 * 1024 + 1)
        if len(data) > self.settings.max_resume_size_mb * 1024 * 1024:
            raise ResumeParseError(f"简历不能超过 {self.settings.max_resume_size_mb} MB")

        upload_dir = await asyncio.to_thread(lambda: Path(self.settings.upload_dir).resolve())
        await asyncio.to_thread(upload_dir.mkdir, parents=True, exist_ok=True)
        job = ResumeProcessingJob(
            owner_id=self.owner_id,
            filename=filename,
            file_path=str(upload_dir / f"{uuid.uuid4()}.pdf"),
            status="PENDING",
            progress=5,
            message="文件已上传，等待处理",
        )
        self.repository.add(job)
        await asyncio.to_thread(Path(job.file_path).write_bytes, data)
        await self.session.commit()
        await self.session.refresh(job)
        from app.tasks.resume import process_resume_job

        try:
            process_resume_job.delay(str(job.id))
        except Exception as exc:
            job.status = "FAILED"
            job.error = "任务队列不可用，请确认 Redis 和 Worker 已启动"
            job.message = "任务提交失败"
            await self.session.commit()
            raise ResumeParseError(job.error) from exc
        return ResumeUploadResponse(
            job_id=job.id,
            filename=job.filename,
            status=job.status,
            progress=job.progress,
            message=job.message,
            created_at=job.created_at,
        )

    async def process_job(self, job_id: uuid.UUID) -> None:
        job = await self.repository.get_job_unscoped(job_id)
        if job is None or job.status == "SUCCEEDED":
            return
        job.status = "PROCESSING"
        job.attempts += 1
        job.progress = 15
        job.message = "正在解析 PDF"
        job.error = None
        await self.session.commit()

        data = await asyncio.to_thread(Path(job.file_path).read_bytes)
        parsed = await asyncio.to_thread(parse_resume_pdf, data)
        await self._progress(job, 35, "正在切分简历内容")
        chunks = split_resume(parsed.text, self.settings)
        if not chunks:
            raise ResumeParseError("简历切分后没有有效内容")

        embeddings: list[list[float]] = []
        for start in range(0, len(chunks), 10):
            embeddings.extend(await self.llm.embed(chunks[start : start + 10]))
            percent = 45 + round(min(start + 10, len(chunks)) / len(chunks) * 45)
            await self._progress(job, percent, "正在写入向量库")

        resume = Resume(
            owner_id=job.owner_id,
            filename=job.filename,
            content=parsed.text,
            parser=parsed.parser,
        )
        resume.chunks = [
            ResumeChunk(chunk_index=index, content=chunk, embedding=embedding)
            for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True))
        ]
        self.repository.add(resume)
        await self.session.flush()
        job.resume_id = resume.id
        job.status = "SUCCEEDED"
        job.progress = 100
        job.message = f"处理完成，共 {len(chunks)} 个向量片段"
        job.error = None
        await self.session.commit()

    async def get_job(self, job_id: uuid.UUID) -> ResumeJobResponse:
        job = await self.repository.get_job(job_id, self.owner_id)
        if job is None:
            raise NotFoundError("简历处理任务不存在")
        return ResumeJobResponse.model_validate(job)

    async def retry_job(self, job_id: uuid.UUID) -> ResumeJobResponse:
        job = await self.repository.get_job(job_id, self.owner_id)
        if job is None:
            raise NotFoundError("简历处理任务不存在")
        if job.status != "FAILED":
            raise ResumeParseError("只有失败的任务可以重试")
        file_exists = await asyncio.to_thread(Path(job.file_path).is_file)
        if not file_exists:
            raise ResumeParseError("原始 PDF 已不存在，请重新上传")
        job.status = "PENDING"
        job.progress = 5
        job.message = "等待重新处理"
        job.error = None
        await self.session.commit()
        from app.tasks.resume import process_resume_job

        process_resume_job.delay(str(job.id))
        return ResumeJobResponse.model_validate(job)

    async def mark_job_failure(self, job_id: uuid.UUID, error: str, *, retrying: bool) -> None:
        job = await self.repository.get_job_unscoped(job_id)
        if job is None:
            return
        job.status = "RETRYING" if retrying else "FAILED"
        job.message = "处理失败，准备自动重试" if retrying else "处理失败"
        job.error = error[:1000]
        await self.session.commit()

    async def _progress(self, job: ResumeProcessingJob, progress: int, message: str) -> None:
        job.progress = progress
        job.message = message
        await self.session.commit()

    async def list(self, query: str = "") -> list[ResumeListItemResponse]:
        rows = await self.repository.list_with_counts(self.owner_id, query)
        return [
            ResumeListItemResponse(
                id=resume.id,
                filename=resume.filename,
                parser=resume.parser,
                chunk_count=chunk_count,
                interview_count=interview_count,
                preview=" ".join(resume.content.split())[:140],
                created_at=resume.created_at,
            )
            for resume, chunk_count, interview_count in rows
        ]

    async def detail(self, resume_id: uuid.UUID) -> ResumeDetailResponse:
        resume = await self.repository.get_with_chunks(resume_id, self.owner_id)
        if resume is None:
            raise NotFoundError("简历不存在")
        interviews = await self.repository.list_linked_interviews(resume_id, self.owner_id)
        links = [
            ResumeInterviewLinkResponse(
                id=item.id,
                skill_name=item.skill_name,
                difficulty=item.difficulty,
                status=item.status,
                overall_score=item.report.overall_score if item.report else None,
                created_at=item.created_at,
            )
            for item in interviews
        ]
        return ResumeDetailResponse(
            id=resume.id,
            filename=resume.filename,
            parser=resume.parser,
            content=resume.content,
            chunk_count=len(resume.chunks),
            created_at=resume.created_at,
            interviews=links,
        )

    async def delete(self, resume_id: uuid.UUID) -> None:
        resume = await self.repository.get_for_owner(resume_id, self.owner_id)
        if resume is None:
            raise NotFoundError("简历不存在")
        await self.repository.delete(resume)
        await self.session.commit()
