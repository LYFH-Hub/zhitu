import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_cache, get_current_user
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.interview import InterviewSession
from app.models.resume import Resume, ResumeProcessingJob
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.auth import (
    AuthResponse,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.cache import InterviewCache

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
async def register(
    payload: RegisterRequest, session: AsyncSession = Depends(get_db)
) -> AuthResponse:
    await session.execute(text("SELECT pg_advisory_xact_lock(2080717)"))
    repository = UserRepository(session)
    if await repository.get_by_email(payload.email):
        raise AppError("该邮箱已注册", code="EMAIL_EXISTS", status_code=409)
    is_first_user = (await session.scalar(select(func.count(User.id))) or 0) == 0
    user = User(
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
    )
    repository.add(user)
    try:
        await session.flush()
        if is_first_user:
            await session.execute(
                update(Resume).where(Resume.owner_id.is_(None)).values(owner_id=user.id)
            )
            await session.execute(
                update(InterviewSession)
                .where(InterviewSession.owner_id.is_(None))
                .values(owner_id=user.id)
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError("该邮箱已注册", code="EMAIL_EXISTS", status_code=409) from exc
    await session.refresh(user)
    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db)) -> AuthResponse:
    user = await UserRepository(session).get_by_email(payload.email.strip().lower())
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError("邮箱或密码错误", code="INVALID_CREDENTIALS", status_code=401)
    return _auth_response(user)


@router.get("/me", response_model=UserResponse)
async def account(user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/logout", status_code=204)
async def logout(_user: User = Depends(get_current_user)) -> Response:
    return Response(status_code=204)


@router.delete("/account", status_code=204)
async def delete_account(
    payload: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    cache: InterviewCache = Depends(get_cache),
) -> Response:
    if payload.confirmation != "DELETE":
        raise AppError("请输入 DELETE 确认注销", code="CONFIRMATION_REQUIRED", status_code=422)
    if not verify_password(payload.password, user.password_hash):
        raise AppError("密码错误", code="INVALID_CREDENTIALS", status_code=401)
    file_paths = list(
        (
            await session.scalars(
                select(ResumeProcessingJob.file_path).where(ResumeProcessingJob.owner_id == user.id)
            )
        ).all()
    )
    session_ids = list(
        (
            await session.scalars(
                select(InterviewSession.id).where(InterviewSession.owner_id == user.id)
            )
        ).all()
    )
    await session.delete(user)
    await session.commit()
    for file_path in file_paths:
        await asyncio.to_thread(Path(file_path).unlink, missing_ok=True)
    for session_id in session_ids:
        await cache.delete_snapshot(session_id)
    return Response(status_code=204)


def _auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id), user=UserResponse.model_validate(user)
    )
