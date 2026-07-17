from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.llm.client import LLMClient
from app.models.user import User
from app.repositories.user import UserRepository
from app.services.cache import InterviewCache

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("请先登录", code="AUTH_REQUIRED", status_code=401)
    user_id = decode_access_token(credentials.credentials)
    user = await UserRepository(session).get_by_id(user_id)
    if user is None:
        raise AppError("登录账号不存在", code="INVALID_TOKEN", status_code=401)
    return user


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


def get_cache(request: Request) -> InterviewCache:
    return request.app.state.cache


async def enforce_rate_limit(
    request: Request,
    cache: InterviewCache = Depends(get_cache),
) -> None:
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    forwarded = request.headers.get("x-forwarded-for", "")
    client_key = forwarded.split(",", 1)[0].strip() if forwarded else ""
    if not client_key:
        client_key = request.client.host if request.client else "unknown"
    if not await cache.allow_request(client_key):
        raise AppError("请求过于频繁，请稍后再试", code="RATE_LIMITED", status_code=429)
