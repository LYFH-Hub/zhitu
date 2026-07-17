import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import Base


class BaseRepository[ModelT: Base]:
    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    async def get_by_id(self, item_id: uuid.UUID) -> ModelT | None:
        return await self.session.scalar(select(self.model).where(self.model.id == item_id))

    def add(self, item: ModelT) -> ModelT:
        self.session.add(item)
        return item
