from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "职途面试官"
    app_version: str = "0.2.0"
    api_prefix: str = "/api"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://interview:interview@localhost:55432/interview"
    redis_url: str = "redis://localhost:56379/0"

    dashscope_api_key: SecretStr | None = None
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model: str = "qwen-plus"
    embedding_model: str = "text-embedding-v4"
    embedding_dimensions: int = 1024
    llm_timeout_seconds: float = 60.0

    frontend_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
        ]
    )
    max_resume_size_mb: int = 8
    resume_chunk_size: int = 500
    resume_chunk_overlap: int = 80
    retrieval_top_k: int = 4
    redis_session_ttl_seconds: int = 86400
    rate_limit_per_minute: int = 30
    auth_secret_key: SecretStr = SecretStr("change-this-local-development-secret")
    auth_token_expire_hours: int = 72
    metrics_token: SecretStr | None = None
    upload_dir: str = "uploads"
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    @field_validator("frontend_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def dashscope_key(self) -> str:
        if self.dashscope_api_key is None:
            return ""
        return self.dashscope_api_key.get_secret_value()

    @property
    def auth_secret(self) -> str:
        return self.auth_secret_key.get_secret_value()

    @property
    def metrics_access_token(self) -> str:
        return self.metrics_token.get_secret_value() if self.metrics_token else ""

    @property
    def task_broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def task_result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
