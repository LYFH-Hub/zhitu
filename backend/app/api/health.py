from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_cache, get_llm
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.session import get_db
from app.llm.client import LLMClient
from app.services.cache import InterviewCache

router = APIRouter(tags=["system"])


@router.get("/metrics", include_in_schema=False)
async def metrics(request: Request) -> Response:
    expected = get_settings().metrics_access_token
    if expected and request.headers.get("x-metrics-token") != expected:
        raise AppError("指标接口未授权", code="METRICS_UNAUTHORIZED", status_code=401)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/health")
async def health_check(
    session: AsyncSession = Depends(get_db),
    cache: InterviewCache = Depends(get_cache),
    llm: LLMClient = Depends(get_llm),
) -> dict[str, Any]:
    await session.execute(text("SELECT 1"))
    redis_ready = await cache.ping()
    return {
        "status": "ok",
        "database": "ready",
        "redis": "ready" if redis_ready else "unavailable",
        "model_configured": bool(llm.settings.dashscope_key),
        "llm_model": llm.settings.llm_model,
        "embedding_model": llm.settings.embedding_model,
    }
