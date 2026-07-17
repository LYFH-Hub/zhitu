"""Run a small, synthetic concurrency check against test infrastructure only."""

import asyncio
import json
import os
import time
import uuid
from collections.abc import AsyncIterator
from statistics import median
from typing import Any

from httpx import ASGITransport, AsyncClient


class FakeLLM:
    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * 1024 for _ in texts]

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        return {"need_follow_up": False, "reason": "synthetic benchmark"}

    async def stream_text(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.6,
    ) -> AsyncIterator[str]:
        for token in ("请说明", "一次接口", "性能优化", "的完整过程？"):
            await asyncio.sleep(0.005)
            yield token


def percentile(values: list[float], percentage: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * percentage)))
    return ordered[index]


async def prepare_user(client: AsyncClient, batch: int, index: int) -> dict[str, str]:
    password = "benchmark-password-123"
    ip = f"10.{batch}.{index // 250}.{index % 250 + 1}"
    register = await client.post(
        "/api/auth/register",
        headers={"X-Forwarded-For": ip},
        json={
            "email": f"benchmark-{uuid.uuid4()}@example.com",
            "display_name": f"并发验证 {index + 1}",
            "password": password,
        },
    )
    register.raise_for_status()
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}
    created = await client.post(
        "/api/interviews",
        headers=headers,
        json={
            "resume_id": None,
            "skill_id": "python-backend",
            "difficulty": "实习",
            "question_count": 8,
        },
    )
    created.raise_for_status()
    return {
        "token": token,
        "ip": ip,
        "password": password,
        "session_id": created.json()["id"],
    }


async def run_start(client: AsyncClient, user: dict[str, str]) -> tuple[bool, float]:
    started = time.perf_counter()
    response = await client.post(
        f"/api/interviews/{user['session_id']}/start/stream",
        headers={
            "Authorization": f"Bearer {user['token']}",
            "X-Forwarded-For": user["ip"],
        },
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    succeeded = (
        response.status_code == 200
        and "event: token" in response.text
        and "event: complete" in response.text
    )
    return succeeded, elapsed_ms


async def verify_isolation(client: AsyncClient, users: list[dict[str, str]]) -> bool:
    checks = []
    for index, user in enumerate(users):
        neighbor = users[(index + 1) % len(users)]
        headers = {
            "Authorization": f"Bearer {user['token']}",
            "X-Forwarded-For": user["ip"],
        }
        own = await client.get(f"/api/interviews/{user['session_id']}", headers=headers)
        foreign = await client.get(f"/api/interviews/{neighbor['session_id']}", headers=headers)
        checks.append(own.status_code == 200 and foreign.status_code == 404)
    return all(checks)


async def cleanup_user(client: AsyncClient, user: dict[str, str]) -> None:
    await client.request(
        "DELETE",
        "/api/auth/account",
        headers={
            "Authorization": f"Bearer {user['token']}",
            "X-Forwarded-For": user["ip"],
        },
        json={"password": user["password"], "confirmation": "DELETE"},
    )


async def run_batch(client: AsyncClient, concurrency: int) -> dict[str, Any]:
    users = await asyncio.gather(
        *(prepare_user(client, concurrency, index) for index in range(concurrency))
    )
    try:
        results = await asyncio.gather(*(run_start(client, user) for user in users))
        latencies = [elapsed for _, elapsed in results]
        successes = sum(1 for succeeded, _ in results if succeeded)
        isolation_passed = await verify_isolation(client, users)
        return {
            "virtual_users": concurrency,
            "successful_starts": successes,
            "error_rate_percent": round((concurrency - successes) / concurrency * 100, 2),
            "response_p50_ms": round(median(latencies), 2),
            "response_p95_ms": round(percentile(latencies, 0.95), 2),
            "cross_user_isolation": "passed" if isolation_passed else "failed",
        }
    finally:
        await asyncio.gather(*(cleanup_user(client, user) for user in users))


async def run() -> dict[str, Any]:
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url.rstrip("/").endswith("interview_test"):
        raise RuntimeError("Refusing to run: DATABASE_URL must end with interview_test")
    if os.getenv("RUN_CONCURRENCY_BENCHMARK") != "1":
        raise RuntimeError("Set RUN_CONCURRENCY_BENCHMARK=1 to confirm synthetic test execution")

    from app.main import app

    async with app.router.lifespan_context(app):
        app.state.llm = FakeLLM()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://benchmark") as client:
            batches = [await run_batch(client, size) for size in (5, 10)]
    return {
        "scope": "synthetic ASGI test with fake LLM; not production capacity",
        "database": "interview_test",
        "batches": batches,
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
