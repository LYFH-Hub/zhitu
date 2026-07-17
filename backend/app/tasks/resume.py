import asyncio
import logging
import uuid

from app.database.session import AsyncSessionFactory, close_database
from app.llm.client import LLMClient
from app.services.resume import ResumeService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=2, name="resume.process")
def process_resume_job(self, job_id: str) -> None:  # type: ignore[no-untyped-def]
    parsed_id = uuid.UUID(job_id)
    try:
        asyncio.run(_process(parsed_id))
    except Exception as exc:
        retrying = self.request.retries < self.max_retries
        logger.exception("Resume processing failed", extra={"job_id": job_id})
        asyncio.run(_mark_failure(parsed_id, str(exc), retrying=retrying))
        if retrying:
            raise self.retry(exc=exc, countdown=2 ** (self.request.retries + 1)) from exc
        raise


async def _process(job_id: uuid.UUID) -> None:
    try:
        async with AsyncSessionFactory() as session:
            service = ResumeService(session, LLMClient(), uuid.UUID(int=0))
            await service.process_job(job_id)
    finally:
        await close_database()


async def _mark_failure(job_id: uuid.UUID, error: str, *, retrying: bool) -> None:
    try:
        async with AsyncSessionFactory() as session:
            service = ResumeService(session, LLMClient(), uuid.UUID(int=0))
            await service.mark_job_failure(job_id, error, retrying=retrying)
    finally:
        await close_database()
