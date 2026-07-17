import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.role import TargetRole


class RoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_accessible(self, owner_id: uuid.UUID) -> list[TargetRole]:
        statement = (
            select(TargetRole)
            .where(or_(TargetRole.owner_id.is_(None), TargetRole.owner_id == owner_id))
            .order_by(TargetRole.owner_id.nulls_first(), TargetRole.created_at, TargetRole.title)
        )
        return list((await self.session.scalars(statement)).all())

    async def get_accessible(self, role_id: uuid.UUID, owner_id: uuid.UUID) -> TargetRole | None:
        return await self.session.scalar(
            select(TargetRole).where(
                TargetRole.id == role_id,
                or_(TargetRole.owner_id.is_(None), TargetRole.owner_id == owner_id),
            )
        )

    async def get_owned(self, role_id: uuid.UUID, owner_id: uuid.UUID) -> TargetRole | None:
        return await self.session.scalar(
            select(TargetRole).where(
                TargetRole.id == role_id,
                TargetRole.owner_id == owner_id,
            )
        )

    def add(self, role: TargetRole) -> TargetRole:
        self.session.add(role)
        return role

    async def delete(self, role: TargetRole) -> None:
        await self.session.delete(role)
