import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_llm
from app.database.session import get_db
from app.llm.client import LLMClient
from app.models.user import User
from app.schemas.resume import (
    ResumeDetailResponse,
    ResumeJobResponse,
    ResumeListItemResponse,
    ResumeUploadResponse,
)
from app.services.resume import ResumeService

router = APIRouter(prefix="/resumes", tags=["resumes"])


def get_service(
    session: AsyncSession = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    user: User = Depends(get_current_user),
) -> ResumeService:
    return ResumeService(session, llm, user.id)


@router.post("", response_model=ResumeUploadResponse, status_code=202)
async def upload_resume(
    file: UploadFile = File(...),
    service: ResumeService = Depends(get_service),
) -> ResumeUploadResponse:
    return await service.upload(file)


@router.get("/jobs/{job_id}", response_model=ResumeJobResponse)
async def get_resume_job(
    job_id: uuid.UUID,
    service: ResumeService = Depends(get_service),
) -> ResumeJobResponse:
    return await service.get_job(job_id)


@router.post("/jobs/{job_id}/retry", response_model=ResumeJobResponse)
async def retry_resume_job(
    job_id: uuid.UUID,
    service: ResumeService = Depends(get_service),
) -> ResumeJobResponse:
    return await service.retry_job(job_id)


@router.get("", response_model=list[ResumeListItemResponse])
async def list_resumes(
    query: str = Query("", max_length=100),
    service: ResumeService = Depends(get_service),
) -> list[ResumeListItemResponse]:
    return await service.list(query)


@router.get("/{resume_id}", response_model=ResumeDetailResponse)
async def get_resume(
    resume_id: uuid.UUID,
    service: ResumeService = Depends(get_service),
) -> ResumeDetailResponse:
    return await service.detail(resume_id)


@router.delete("/{resume_id}", status_code=204)
async def delete_resume(
    resume_id: uuid.UUID,
    service: ResumeService = Depends(get_service),
) -> Response:
    await service.delete(resume_id)
    return Response(status_code=204)
