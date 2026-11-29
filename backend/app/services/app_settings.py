"""Service for persisting and loading runtime application settings."""
import json
import logging
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.app_setting import AppSetting

logger = logging.getLogger(__name__)

def is_polling_paused() -> bool:
    return str(getattr(settings, 'pihole_polling_paused', os.environ.get('PIHOLE_POLLING_PAUSED', 'false'))).lower() in ('1', 'true', 'yes')


def parse_llm_models() -> dict[str, str]:
    """Return settings.llm_models normalized as a mutable dictionary."""
    raw = getattr(settings, "llm_models", None)
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return dict(parsed)
        except Exception:
            pass
    return {}


def get_ollama_model() -> str:
    """Return the active Ollama classification model name."""
    models_dict = parse_llm_models()
    model = models_dict.get("ollama") or getattr(settings, "ollama_model", None)
    return str(model) if model else "llama2"


def apply_setting_to_memory(key: str, value: str) -> None:
    """Apply a persisted setting key/value to the in-memory settings and process env."""
    if key == "ollama_base_url":
        object.__setattr__(settings, "ollama_base_url", value)
        os.environ["OLLAMA_BASE_URL"] = value
    elif key == "ollama_model":
        models_dict = parse_llm_models()
        models_dict["ollama"] = value
        object.__setattr__(settings, "llm_models", models_dict)
        object.__setattr__(settings, "ollama_model", value)
        os.environ["OLLAMA_MODEL"] = value
        os.environ["LLM_MODELS"] = json.dumps(models_dict)
    elif key == "embedding_model":
        object.__setattr__(settings, "embedding_model", value)
        os.environ["EMBEDDING_MODEL"] = value
    elif key == "pihole_url":
        object.__setattr__(settings, "pihole_url", value)
        os.environ["PIHOLE_URL"] = value
    elif key == "pihole_password":
        object.__setattr__(settings, "pihole_password", value or None)
        os.environ["PIHOLE_PASSWORD"] = value
    elif key == "pihole_url_2":
        object.__setattr__(settings, "pihole_url_2", value or None)
        os.environ["PIHOLE_URL_2"] = value
    elif key == "pihole_password_2":
        object.__setattr__(settings, "pihole_password_2", value or None)
        os.environ["PIHOLE_PASSWORD_2"] = value
    elif key == "pihole_polling_paused":
        paused = str(value).lower() in ("1", "true", "yes")
        object.__setattr__(settings, "pihole_polling_paused", paused)
        os.environ["PIHOLE_POLLING_PAUSED"] = "true" if paused else "false"


async def save_persisted_settings(db: AsyncSession, updates: dict[str, str]) -> None:
    """Persist settings key/value pairs in the database and apply them in memory."""
    if not updates:
        return

    result = await db.execute(
        select(AppSetting).where(AppSetting.key.in_(list(updates.keys())))
    )
    existing = {row.key: row for row in result.scalars().all()}

    for key, value in updates.items():
        if key in existing:
            existing[key].value = value
        else:
            db.add(AppSetting(key=key, value=value))
        apply_setting_to_memory(key, value)

    await db.commit()


async def load_persisted_settings(db: AsyncSession) -> dict[str, str]:
    """Load persisted settings from the database and apply them in memory."""
    result = await db.execute(select(AppSetting))
    loaded: dict[str, str] = {}
    for row in result.scalars().all():
        apply_setting_to_memory(row.key, row.value)
        loaded[row.key] = row.value
    return loaded


def upsert_env_file(updates: dict[str, str]) -> None:
    """Best-effort update of .env files on disk so restarts/recreates stay in sync."""
    candidates = [Path("/app/.env"), Path(".env")]
    resolved_file = Path(__file__).resolve()
    if len(resolved_file.parents) > 3:
        candidates.append(resolved_file.parents[3] / ".env")

    visited: set[Path] = set()
    for env_path in candidates:
        try:
            resolved = env_path.resolve()
        except OSError:
            resolved = env_path
        if resolved in visited or not env_path.exists():
            continue
        visited.add(resolved)

        try:
            lines = env_path.read_text().splitlines()
            seen: set[str] = set()
            new_lines: list[str] = []
            for line in lines:
                key = (
                    line.split("=", 1)[0].strip()
                    if "=" in line and not line.lstrip().startswith("#")
                    else None
                )
                if key in updates:
                    new_lines.append(f"{key}={updates[key]}")
                    seen.add(key)
                else:
                    new_lines.append(line)
            for k, v in updates.items():
                if k not in seen:
                    new_lines.append(f"{k}={v}")
            env_path.write_text("\n".join(new_lines) + "\n")
        except OSError as exc:
            logger.warning("Could not update %s: %s", env_path, exc)
