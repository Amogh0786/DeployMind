"""Application configuration for DeployMind backend."""

from __future__ import annotations

from pathlib import Path
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed environment settings loaded from .env and process environment."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(ROOT_DIR / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hindsight_api_url: str = Field(
        default="https://api.hindsight.vectorize.io",
        alias="HINDSIGHT_API_URL",
    )
    hindsight_api_key: str = Field(default="", alias="HINDSIGHT_API_KEY")
    hindsight_bank_id: str = Field(
        default="deploymind-prod-bank",
        alias="HINDSIGHT_BANK_ID",
    )

    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_primary_model: str = Field(
        default="openai/gpt-oss-120b",
        alias="GROQ_PRIMARY_MODEL",
    )
    groq_fallback_model: str = Field(
        default="qwen/qwen3-32b",
        alias="GROQ_FALLBACK_MODEL",
    )

    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_hindsight_credentials(self) -> bool:
        return bool(self.hindsight_api_key.strip())

    @property
    def has_groq_credentials(self) -> bool:
        return bool(self.groq_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
