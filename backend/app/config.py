"""Application configuration using pydantic-settings."""

import json
import os
from functools import lru_cache
from typing import Any, List, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env file if it exists
ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
if os.path.exists(ENV_FILE):
    from dotenv import load_dotenv
    load_dotenv(ENV_FILE)


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="allow",
        env_file=".env",
        env_file_encoding="utf-8",
    )

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://donuthole:donuthole_secret@localhost:5432/donuthole"
    )
    debug: bool = Field(default=False)

    # Pi-hole
    pihole_url: str = Field(default="http://pihole:80")
    pihole_password: Optional[str] = Field(default=None, description="Pi-hole web or app password")
    pihole_url_2: Optional[str] = Field(default=None, description="Optional second Pi-hole URL")
    pihole_password_2: Optional[str] = Field(default=None, description="Optional second Pi-hole password")
    pihole_poll_interval: int = Field(default=300)  # 5 minutes

    # JWT Authentication - pydantic-settings with case_sensitive=False
    # automatically maps ADMIN_USERNAME -> admin_username
    jwt_secret: str = Field(default="change_me_in_production")
    admin_username: str = Field(default="admin")
    admin_password: str = Field(default="change_me")

    # LLM Providers
    openai_api_key: Optional[str] = Field(default=None)
    anthropic_api_key: Optional[str] = Field(default=None)
    ollama_base_url: str = Field(default="http://localhost:11434")

    # New LLM Providers (priority chain)
    opencode_zen_api_key: Optional[str] = Field(default=None)
    zai_api_key: Optional[str] = Field(default=None)
    openrouter_api_key: Optional[str] = Field(default=None)
    lmstudio_base_url: str = Field(default="http://localhost:1234")

    # LLM Provider Chain (priority order) - stored as string, parsed at init
    llm_provider_chain: Any = Field(default=["opencode_zen", "ollama"])

    # Per-provider model defaults - stored as string, parsed at init
    llm_models: Any = Field(
        default={
            "opencode_zen": "minimax-m2.5-free",
            "ollama": "llama2",
            "ollama_embedding": "nomic-ai/nomic-embed-text-v1.5",  # Efficient embedding model
        }
    )

    # Rate limiting
    llm_request_delay_seconds: float = Field(default=2.0)

    # Pricing
    openrouter_pricing_url: str = Field(default="https://models.dev/api.json")
    pricing_cache_hours: int = Field(default=168)  # 7 days

    # Vector/Embedding - use ollama since openai is not available
    embedding_provider: str = Field(default="ollama")
    embedding_model: str = Field(default="nomic-ai/nomic-embed-text-v1.5")
    embedding_dimensions: int = Field(default=768)  # OpenAI-compatible embedding dimension
    vector_similarity_threshold: float = Field(default=0.85)

    # Export
    export_path: str = Field(default="/app/exports")

    # CORS - allow all origins for development
    # Can be set via CORS_ORIGINS env var (comma-separated), or use "*" for all
    cors_origins: Optional[List[str]] = Field(default=["*"])
    # Number of days to keep aggregated time-series stats before recalculating
    timeseries_lookback_days: int = Field(default=60)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse comma-separated CORS origins from env var."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @model_validator(mode="before")
    @classmethod
    def parse_env_fields(cls, values: dict) -> dict:
        """Parse string fields from environment variables."""
        # Parse llm_provider_chain (comma-separated string to list)
        if "llm_provider_chain" in values and isinstance(values["llm_provider_chain"], str):
            providers = values["llm_provider_chain"]
            values["llm_provider_chain"] = [p.strip() for p in providers.split(",") if p.strip()]

        # Parse llm_models (JSON string to dict)
        if "llm_models" in values and isinstance(values["llm_models"], str):
            try:
                values["llm_models"] = json.loads(values["llm_models"])
            except json.JSONDecodeError:
                values["llm_models"] = {
                    "opencode_zen": "opencode/claude-3-5-haiku",
                    "zai": "glm-4.7",
                    "openrouter": "openai/gpt-4o-mini",
                    "lmstudio": "llama-3.1-8b",
                    "ollama": "llama2",
                }

        return values

    # Default CORS if not provided
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.cors_origins is None:
            self.cors_origins = [
                "http://localhost:5173",
                "http://localhost:5174",
                "http://127.0.0.1:5173",
                "http://127.0.0.1:5174",
            ]

    # API
    api_v1_prefix: str = Field(default="/api/v1")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
