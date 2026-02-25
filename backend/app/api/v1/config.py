"""Configuration API routes."""
from fastapi import APIRouter

from app.config import settings

router = APIRouter(prefix="/config", tags=["config"])


def mask_api_key(key: str | None, prefix: str = "sk-") -> str | None:
    """Mask API key, showing only last 4 characters."""
    if not key:
        return None
    if len(key) <= 8:
        return f"{prefix}****"
    return f"{prefix}****{key[-4:]}"


@router.get("/settings")
async def get_settings():
    """Return non-sensitive configuration settings."""
    return {
        "pihole_url": settings.pihole_url,
        "pihole_poll_interval": settings.pihole_poll_interval,
        "openai_api_key": mask_api_key(settings.openai_api_key, "sk-"),
        "anthropic_api_key": mask_api_key(settings.anthropic_api_key, "sk-ant-"),
        "ollama_base_url": settings.ollama_base_url,
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
        "vector_similarity_threshold": settings.vector_similarity_threshold,
    }
