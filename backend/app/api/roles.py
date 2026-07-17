import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_llm
from app.database.session import get_db
from app.llm.client import LLMClient
from app.models.user import User
from app.schemas.role import RoleCreateRequest, RoleRecommendationResponse, RoleResponse
from app.services.role import RoleService

router = APIRouter(prefix="/roles", tags=["roles"])


def get_service(
    session: AsyncSession = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    user: User = Depends(get_current_user),
) -> RoleService:
    return RoleService(session, llm, user.id)


@router.get("", response_model=list[RoleResponse])
async def list_roles(service: RoleService = Depends(get_service)) -> list[RoleResponse]:
    return await service.list()


@router.post("", response_model=RoleResponse, status_code=201)
async def create_role(
    payload: RoleCreateRequest,
    service: RoleService = Depends(get_service),
) -> RoleResponse:
    return await service.create(payload)


@router.get("/recommendations", response_model=list[RoleRecommendationResponse])
async def recommend_roles(
    resume_id: uuid.UUID = Query(...),
    service: RoleService = Depends(get_service),
) -> list[RoleRecommendationResponse]:
    return await service.recommendations(resume_id)


@router.put("/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: uuid.UUID,
    payload: RoleCreateRequest,
    service: RoleService = Depends(get_service),
) -> RoleResponse:
    return await service.update(role_id, payload)


@router.delete("/{role_id}", status_code=204)
async def delete_role(
    role_id: uuid.UUID,
    service: RoleService = Depends(get_service),
) -> Response:
    await service.delete(role_id)
    return Response(status_code=204)
