"""Configuration API routes."""
import json
from typing import Optional
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.dependencies import get_current_user
from app.database import get_db
from app.llm.router import reset_llm_router
from app.services.app_settings import (
    get_ollama_model,
    is_polling_paused,
    load_persisted_settings,
    parse_llm_models,
    save_persisted_settings,
    upsert_env_file,
)

router = APIRouter(prefix="/config", tags=["config"])


def mask_api_key(key: str | None, prefix: str = "sk-") -> str | None:
    """Mask API key, showing only last 4 characters."""
    if not key:
        return None
    if len(key) <= 8:
        return f"{prefix}****"
    return f"{prefix}****{key[-4:]}"


class PiHoleConfigUpdate(BaseModel):
    pihole_url: str
    pihole_password: Optional[str] = None
    pihole_url_2: Optional[str] = None
    pihole_password_2: Optional[str] = None
    pihole_polling_paused: Optional[bool] = None


@router.get("/settings")
async def get_settings(
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Return non-sensitive configuration settings."""
    await load_persisted_settings(db)
    response.headers["Cache-Control"] = "no-store"
    return {
        "pihole_url": settings.pihole_url,
        "pihole_has_password": bool(settings.pihole_password),
        "pihole_url_2": settings.pihole_url_2 or "",
        "pihole_has_password_2": bool(settings.pihole_password_2),
        "pihole_poll_interval": settings.pihole_poll_interval,
        "pihole_polling_paused": is_polling_paused(),
        "openai_api_key": mask_api_key(settings.openai_api_key, "sk-"),
        "anthropic_api_key": mask_api_key(settings.anthropic_api_key, "sk-ant-"),
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": get_ollama_model(),
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
        "vector_similarity_threshold": settings.vector_similarity_threshold,
    }


@router.put("/pihole")
async def update_pihole_settings(
    payload: PiHoleConfigUpdate,
    user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update Pi-hole #1 and optional Pi-hole #2 settings in DB, memory, and .env."""
    pihole_url_1 = payload.pihole_url.strip()
    url2 = (payload.pihole_url_2 or "").strip()

    db_updates: dict[str, str] = {
        "pihole_url": pihole_url_1,
        "pihole_url_2": url2,
    }
    env_updates: dict[str, str] = {
        "PIHOLE_URL": pihole_url_1,
        "PIHOLE_URL_2": url2,
    }

    if payload.pihole_password is not None and payload.pihole_password != "":
        db_updates["pihole_password"] = payload.pihole_password
        env_updates["PIHOLE_PASSWORD"] = payload.pihole_password

    if payload.pihole_password_2 is not None and payload.pihole_password_2 != "":
        db_updates["pihole_password_2"] = payload.pihole_password_2
        env_updates["PIHOLE_PASSWORD_2"] = payload.pihole_password_2
    elif not url2:
        db_updates["pihole_password_2"] = ""
        env_updates["PIHOLE_PASSWORD_2"] = ""

    if payload.pihole_polling_paused is not None:
        paused_str = "true" if payload.pihole_polling_paused else "false"
        db_updates["pihole_polling_paused"] = paused_str
        env_updates["PIHOLE_POLLING_PAUSED"] = paused_str

    await save_persisted_settings(db, db_updates)
    upsert_env_file(env_updates)
    return {
        "pihole_url": settings.pihole_url,
        "pihole_has_password": bool(settings.pihole_password),
        "pihole_url_2": settings.pihole_url_2 or "",
        "pihole_has_password_2": bool(settings.pihole_password_2),
        "pihole_polling_paused": is_polling_paused(),
    }


class OllamaConfigUpdate(BaseModel):
    ollama_base_url: str
    ollama_model: str
    embedding_model: str


@router.put("/ollama")
async def update_ollama_settings(
    payload: OllamaConfigUpdate,
    user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update Ollama URL, classification model, and embedding model in DB, memory, and .env."""
    base_clean = payload.ollama_base_url.strip()
    model_clean = payload.ollama_model.strip()
    embed_clean = payload.embedding_model.strip()

    await save_persisted_settings(
        db,
        {
            "ollama_base_url": base_clean,
            "ollama_model": model_clean,
            "embedding_model": embed_clean,
        },
    )

    models_dict = parse_llm_models()
    models_dict["ollama"] = model_clean
    upsert_env_file({
        "OLLAMA_BASE_URL": base_clean,
        "OLLAMA_MODEL": model_clean,
        "LLM_MODELS": json.dumps(models_dict),
        "EMBEDDING_MODEL": embed_clean,
    })

    reset_llm_router()

    return {
        "ollama_base_url": base_clean,
        "ollama_model": model_clean,
        "embedding_model": embed_clean,
    }
