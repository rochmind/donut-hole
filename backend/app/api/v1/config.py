"""Configuration API routes."""
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import settings
from app.core.dependencies import get_current_user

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


def _upsert_env_file(updates: dict[str, str]):
    for env_path in [Path("/app/.env"), Path(".env")]:
        if env_path.exists():
            lines = env_path.read_text().splitlines()
            seen = set()
            new_lines = []
            for line in lines:
                key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
                if key in updates:
                    new_lines.append(f"{key}={updates[key]}")
                    seen.add(key)
                else:
                    new_lines.append(line)
            for k, v in updates.items():
                if k not in seen:
                    new_lines.append(f"{k}={v}")
            env_path.write_text("\n".join(new_lines) + "\n")


@router.get("/settings")
async def get_settings():
    """Return non-sensitive configuration settings."""
    return {
        "pihole_url": settings.pihole_url,
        "pihole_has_password": bool(settings.pihole_password),
        "pihole_url_2": settings.pihole_url_2 or "",
        "pihole_has_password_2": bool(settings.pihole_password_2),
        "pihole_poll_interval": settings.pihole_poll_interval,
        "openai_api_key": mask_api_key(settings.openai_api_key, "sk-"),
        "anthropic_api_key": mask_api_key(settings.anthropic_api_key, "sk-ant-"),
        "ollama_base_url": settings.ollama_base_url,
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
        "vector_similarity_threshold": settings.vector_similarity_threshold,
    }


@router.put("/pihole")
async def update_pihole_settings(
    payload: PiHoleConfigUpdate,
    user: str = Depends(get_current_user),
):
    """Update Pi-hole #1 and optional Pi-hole #2 settings in memory and .env."""
    settings.pihole_url = payload.pihole_url.strip()
    env_updates = {"PIHOLE_URL": settings.pihole_url}

    if payload.pihole_password is not None and payload.pihole_password != "":
        settings.pihole_password = payload.pihole_password
        env_updates["PIHOLE_PASSWORD"] = payload.pihole_password

    url2 = (payload.pihole_url_2 or "").strip()
    settings.pihole_url_2 = url2 or None
    env_updates["PIHOLE_URL_2"] = url2

    if payload.pihole_password_2 is not None and payload.pihole_password_2 != "":
        settings.pihole_password_2 = payload.pihole_password_2
        env_updates["PIHOLE_PASSWORD_2"] = payload.pihole_password_2
    elif not url2:
        settings.pihole_password_2 = None
        env_updates["PIHOLE_PASSWORD_2"] = ""

    _upsert_env_file(env_updates)
    return {
        "pihole_url": settings.pihole_url,
        "pihole_has_password": bool(settings.pihole_password),
        "pihole_url_2": settings.pihole_url_2 or "",
        "pihole_has_password_2": bool(settings.pihole_password_2),
    }
