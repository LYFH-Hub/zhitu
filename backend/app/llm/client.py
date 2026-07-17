import json
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import Any

from openai import APIError as OpenAIAPIError
from openai import AsyncOpenAI

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.core.metrics import MODEL_CALLS, MODEL_DURATION, MODEL_TOKENS

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        api_key = self.settings.dashscope_key or "not-configured"
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=self.settings.dashscope_base_url,
            timeout=self.settings.llm_timeout_seconds,
            max_retries=2,
        )

    def ensure_configured(self) -> None:
        if not self.settings.dashscope_key:
            raise ExternalServiceError("尚未配置百炼 API Key，请先填写 DASHSCOPE_API_KEY")

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.4,
    ) -> str:
        self.ensure_configured()
        started = time.perf_counter()
        try:
            response = await self.client.chat.completions.create(
                model=self.settings.llm_model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
            )
        except OpenAIAPIError as exc:
            MODEL_CALLS.labels("chat", self.settings.llm_model, "error").inc()
            logger.exception("DashScope chat completion failed")
            raise ExternalServiceError("模型调用失败，请检查百炼额度和模型配置") from exc
        finally:
            MODEL_DURATION.labels("chat", self.settings.llm_model).observe(
                time.perf_counter() - started
            )
        MODEL_CALLS.labels("chat", self.settings.llm_model, "success").inc()
        if response.usage:
            MODEL_TOKENS.labels("chat", self.settings.llm_model, "prompt").inc(
                response.usage.prompt_tokens
            )
            MODEL_TOKENS.labels("chat", self.settings.llm_model, "completion").inc(
                response.usage.completion_tokens
            )
        return response.choices[0].message.content or ""

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        raw = await self.complete(messages, temperature=temperature)
        return self._parse_json_object(raw)

    async def stream_text(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.6,
    ) -> AsyncIterator[str]:
        self.ensure_configured()
        started = time.perf_counter()
        try:
            stream = await self.client.chat.completions.create(
                model=self.settings.llm_model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                stream=True,
            )
            async for chunk in stream:
                token = chunk.choices[0].delta.content if chunk.choices else None
                if token:
                    yield token
            MODEL_CALLS.labels("chat_stream", self.settings.llm_model, "success").inc()
        except OpenAIAPIError as exc:
            MODEL_CALLS.labels("chat_stream", self.settings.llm_model, "error").inc()
            logger.exception("DashScope streaming completion failed")
            raise ExternalServiceError("模型流式调用失败，请检查百炼额度和模型配置") from exc
        finally:
            MODEL_DURATION.labels("chat_stream", self.settings.llm_model).observe(
                time.perf_counter() - started
            )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.ensure_configured()
        if not texts:
            return []
        started = time.perf_counter()
        try:
            response = await self.client.embeddings.create(
                model=self.settings.embedding_model,
                input=texts,
                dimensions=self.settings.embedding_dimensions,
            )
        except OpenAIAPIError as exc:
            MODEL_CALLS.labels("embedding", self.settings.embedding_model, "error").inc()
            logger.exception("DashScope embedding failed")
            raise ExternalServiceError("向量化失败，请确认百炼 Embedding 模型可用") from exc
        finally:
            MODEL_DURATION.labels("embedding", self.settings.embedding_model).observe(
                time.perf_counter() - started
            )
        MODEL_CALLS.labels("embedding", self.settings.embedding_model, "success").inc()
        if response.usage:
            MODEL_TOKENS.labels("embedding", self.settings.embedding_model, "prompt").inc(
                response.usage.prompt_tokens
            )
        vectors = [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
        if vectors and len(vectors[0]) != self.settings.embedding_dimensions:
            actual_dimensions = len(vectors[0])
            raise ExternalServiceError(
                f"Embedding 维度为 {actual_dimensions}，"
                f"项目配置为 {self.settings.embedding_dimensions}"
            )
        return vectors

    @staticmethod
    def _parse_json_object(raw: str) -> dict[str, Any]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
        try:
            value = json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if not match:
                raise ExternalServiceError("模型没有返回有效的 JSON 评价") from None
            try:
                value = json.loads(match.group(0))
            except json.JSONDecodeError as exc:
                raise ExternalServiceError("模型返回的 JSON 评价无法解析") from exc
        if not isinstance(value, dict):
            raise ExternalServiceError("模型评价格式错误")
        return value
