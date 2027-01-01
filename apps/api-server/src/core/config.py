"""Application settings, read from environment variables or a local .env file."""

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

_PROJECT_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    project_name: str = "SentinelOps"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # LLM providers are tried in this order. Each needs a URL and a model to be used,
    # and any service with an OpenAI-compatible API works.
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_secondary_base_url: str = ""
    llm_secondary_api_key: SecretStr = SecretStr("")
    llm_secondary_model: str = ""
    llm_local_base_url: str = ""
    llm_local_model: str = ""
    llm_timeout_seconds: float = Field(default=30, gt=0, le=300)

    # Set DATABASE_URL to override the POSTGRES_* values, for example with SQLite.
    database_url: str | None = None
    postgres_server: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "sentinelops"
    postgres_user: str = "sentinelops"
    postgres_password: SecretStr = SecretStr("")

    # Signs login tokens. Left empty outside production, a random key is made at each start.
    auth_secret_key: SecretStr = SecretStr("")
    auth_token_minutes: int = Field(default=60, ge=1, le=24 * 60)

    # Requests allowed per client address each minute.
    api_rate_limit: int = Field(default=120, ge=1)
    login_rate_limit: int = Field(default=10, ge=1)

    # Where investigations look for evidence. GitHub tools stay off until an owner is set,
    # and Slack stays off until a webhook is set.
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    github_api_url: str = "https://api.github.com"
    github_owner: str = ""
    github_token: SecretStr = SecretStr("")
    slack_webhook_url: SecretStr = SecretStr("")
    # Used for links in messages, for example https://ops.example.com
    dashboard_url: str = Field(default="", pattern=r"^(https?://.+)?$")
    tool_timeout_seconds: float = Field(default=15, gt=0, le=120)

    # "inline" runs investigations inside the API process and needs nothing else.
    # "celery" hands them to separate workers through Redis.
    investigation_runner: Literal["inline", "celery"] = "inline"
    investigation_timeout_seconds: float = Field(default=300, gt=0, le=3600)
    redis_url: str = "redis://localhost:6379/0"

    # Which services exist and depend on each other. Used to judge how risky a fix is.
    topology_path: Path = _PROJECT_ROOT / "configs/topology.yaml"

    # Where similar past incidents are searched. Empty means inside this process.
    qdrant_url: str = ""
    qdrant_api_key: SecretStr = SecretStr("")
    # An OpenAI-compatible embeddings API. Without URL and model, shared words are compared.
    embedding_base_url: str = ""
    embedding_api_key: SecretStr = SecretStr("")
    embedding_model: str = ""
    embedding_min_similarity: float = Field(default=0.6, ge=0, le=1)

    # Approved actions are sent to this address. Empty means people carry them out by hand.
    action_webhook_url: str = Field(default="", pattern=r"^(https?://.+)?$")
    action_webhook_secret: SecretStr = SecretStr("")
    approval_minutes: int = Field(default=30, ge=1, le=24 * 60)

    @model_validator(mode="after")
    def check_auth_secret(self) -> Self:
        length = len(self.auth_secret_key.get_secret_value())
        if length == 0 and self.app_env != "production":
            self.auth_secret_key = SecretStr(secrets.token_urlsafe(48))
        elif length < 32:
            raise ValueError("AUTH_SECRET_KEY must be at least 32 characters")
        return self

    @model_validator(mode="after")
    def check_action_webhook(self) -> Self:
        if self.action_webhook_url and len(self.action_webhook_secret.get_secret_value()) < 32:
            raise ValueError("ACTION_WEBHOOK_SECRET must be at least 32 characters")
        return self

    @computed_field(repr=False)
    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_server,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
