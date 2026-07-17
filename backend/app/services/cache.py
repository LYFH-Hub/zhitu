import json
import time
import uuid
from typing import Any

from redis.asyncio import Redis

from app.core.config import Settings, get_settings


class InterviewCache:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.redis = Redis.from_url(self.settings.redis_url, decode_responses=True)

    async def ping(self) -> bool:
        return bool(await self.redis.ping())

    async def save_snapshot(self, session_id: uuid.UUID, snapshot: dict[str, Any]) -> None:
        await self.redis.set(
            self._session_key(session_id),
            json.dumps(snapshot, ensure_ascii=False, default=str),
            ex=self.settings.redis_session_ttl_seconds,
        )

    async def get_snapshot(self, session_id: uuid.UUID) -> dict[str, Any] | None:
        value = await self.redis.get(self._session_key(session_id))
        if value is None:
            return None
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else None

    async def delete_snapshot(self, session_id: uuid.UUID) -> None:
        await self.redis.delete(self._session_key(session_id))

    async def acquire_lock(self, session_id: uuid.UUID) -> bool:
        return bool(await self.redis.set(self._lock_key(session_id), "1", ex=90, nx=True))

    async def release_lock(self, session_id: uuid.UUID) -> None:
        await self.redis.delete(self._lock_key(session_id))

    async def allow_request(self, client_key: str) -> bool:
        bucket = int(time.time() // 60)
        key = f"rate-limit:{bucket}:{client_key}"
        current = await self.redis.incr(key)
        if current == 1:
            await self.redis.expire(key, 70)
        return current <= self.settings.rate_limit_per_minute

    async def close(self) -> None:
        await self.redis.aclose()

    @staticmethod
    def _session_key(session_id: uuid.UUID) -> str:
        return f"interview:session:{session_id}"

    @staticmethod
    def _lock_key(session_id: uuid.UUID) -> str:
        return f"interview:lock:{session_id}"
