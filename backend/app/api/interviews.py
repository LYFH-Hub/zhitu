import uuid

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_cache, get_current_user, get_llm
from app.database.session import get_db
from app.domain.interview import QUESTION_COUNT_OPTIONS, DifficultyType, InterviewRound
from app.llm.client import LLMClient
from app.models.user import User
from app.schemas.interview import (
    AnswerRequest,
    InterviewAnalyticsResponse,
    InterviewCreateRequest,
    InterviewCreateResponse,
    InterviewDetailResponse,
    InterviewListItemResponse,
    InterviewOptionsResponse,
    InterviewStatsResponse,
    SkillOption,
)
from app.services.cache import InterviewCache
from app.services.interview import InterviewService
from app.skills import SKILLS

router = APIRouter(prefix="/interviews", tags=["interviews"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def get_service(
    session: AsyncSession = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    cache: InterviewCache = Depends(get_cache),
    user: User = Depends(get_current_user),
) -> InterviewService:
    return InterviewService(session, llm, cache, user.id)


@router.get("/options", response_model=InterviewOptionsResponse)
async def interview_options() -> InterviewOptionsResponse:
    return InterviewOptionsResponse(
        skills=[
            SkillOption(
                id=item.id,
                name=item.name,
                description=item.description,
                focus_areas=list(item.focus_areas),
            )
            for item in SKILLS
        ],
        difficulties=[item.value for item in DifficultyType],
        question_counts=list(QUESTION_COUNT_OPTIONS),
        interview_rounds=[item.value for item in InterviewRound],
    )


@router.get("/stats", response_model=InterviewStatsResponse)
async def interview_stats(
    service: InterviewService = Depends(get_service),
) -> InterviewStatsResponse:
    return await service.stats()


@router.get("/analytics", response_model=InterviewAnalyticsResponse)
async def interview_analytics(
    service: InterviewService = Depends(get_service),
) -> InterviewAnalyticsResponse:
    return await service.analytics()


@router.post("", response_model=InterviewCreateResponse, status_code=201)
async def create_interview(
    request: InterviewCreateRequest,
    service: InterviewService = Depends(get_service),
) -> InterviewCreateResponse:
    return await service.create(request)


@router.get("", response_model=list[InterviewListItemResponse])
async def list_interviews(
    query: str = Query("", max_length=100),
    status: str | None = Query(None),
    skill_id: str | None = Query(None),
    service: InterviewService = Depends(get_service),
) -> list[InterviewListItemResponse]:
    return await service.list(query=query, status=status, skill_id=skill_id)


@router.get("/{session_id}", response_model=InterviewDetailResponse)
async def get_interview(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> InterviewDetailResponse:
    return await service.get_detail(session_id)


@router.post("/{session_id}/restart", response_model=InterviewCreateResponse)
async def restart_interview(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> InterviewCreateResponse:
    return await service.restart(session_id)


@router.post("/{session_id}/practice", response_model=InterviewCreateResponse, status_code=201)
async def create_focused_practice(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> InterviewCreateResponse:
    return await service.create_focused_practice(session_id)


@router.delete("/{session_id}", status_code=204)
async def delete_interview(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> Response:
    await service.delete(session_id)
    return Response(status_code=204)


@router.post("/{session_id}/start/stream")
async def start_interview(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> StreamingResponse:
    return StreamingResponse(
        service.stream_start(session_id), media_type="text/event-stream", headers=SSE_HEADERS
    )


@router.post("/{session_id}/answer/stream")
async def answer_interview(
    session_id: uuid.UUID,
    request: AnswerRequest,
    service: InterviewService = Depends(get_service),
) -> StreamingResponse:
    return StreamingResponse(
        service.stream_answer(session_id, request.answer),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@router.post("/{session_id}/finish/stream")
async def finish_interview(
    session_id: uuid.UUID,
    service: InterviewService = Depends(get_service),
) -> StreamingResponse:
    return StreamingResponse(
        service.stream_finish(session_id), media_type="text/event-stream", headers=SSE_HEADERS
    )
