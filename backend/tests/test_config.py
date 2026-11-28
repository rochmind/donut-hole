"""Tests for persistent configuration settings and Ollama runtime reloading."""
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import delete

from app.config import settings
from app.core.auth import create_access_token
from app.llm.ollama import OllamaProvider
from app.models.app_setting import AppSetting
from app.services.app_settings import load_persisted_settings


@pytest.fixture
async def clean_app_settings(test_db):
    """Ensure app_settings table and in-memory settings are restored after each test."""
    orig_ollama_url = settings.ollama_base_url
    orig_embedding_model = settings.embedding_model
    orig_llm_models = settings.llm_models
    orig_ollama_model = getattr(settings, "ollama_model", None)
    orig_pihole_url = settings.pihole_url
    orig_pihole_password = settings.pihole_password
    orig_pihole_url_2 = settings.pihole_url_2
    orig_pihole_password_2 = settings.pihole_password_2
    orig_env = {
        k: os.environ.get(k)
        for k in (
            "OLLAMA_BASE_URL",
            "OLLAMA_MODEL",
            "LLM_MODELS",
            "EMBEDDING_MODEL",
            "PIHOLE_URL",
            "PIHOLE_PASSWORD",
            "PIHOLE_URL_2",
            "PIHOLE_PASSWORD_2",
        )
    }

    await test_db.execute(delete(AppSetting))
    await test_db.commit()

    yield test_db

    await test_db.execute(delete(AppSetting))
    await test_db.commit()

    object.__setattr__(settings, "ollama_base_url", orig_ollama_url)
    object.__setattr__(settings, "embedding_model", orig_embedding_model)
    object.__setattr__(settings, "llm_models", orig_llm_models)
    if orig_ollama_model is not None:
        object.__setattr__(settings, "ollama_model", orig_ollama_model)
    object.__setattr__(settings, "pihole_url", orig_pihole_url)
    object.__setattr__(settings, "pihole_password", orig_pihole_password)
    object.__setattr__(settings, "pihole_url_2", orig_pihole_url_2)
    object.__setattr__(settings, "pihole_password_2", orig_pihole_password_2)
    for key, val in orig_env.items():
        if val is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = val


@pytest.mark.asyncio
async def test_ollama_settings_persist_across_restart(
    client: AsyncClient, clean_app_settings
):
    """PUT /api/v1/config/ollama persists settings in DB across simulated restarts."""
    token = create_access_token(data={"sub": "admin"})
    headers = {"Authorization": f"Bearer {token}"}

    with patch("app.api.v1.config.upsert_env_file") as mock_upsert:
        res = await client.put(
            "/api/v1/config/ollama",
            headers=headers,
            json={
                "ollama_base_url": "  http://192.168.50.7:11434  ",
                "ollama_model": "llama3.2:3b",
                "embedding_model": "all-minilm:33m",
            },
        )
    assert res.status_code == 200
    assert res.json() == {
        "ollama_base_url": "http://192.168.50.7:11434",
        "ollama_model": "llama3.2:3b",
        "embedding_model": "all-minilm:33m",
    }
    mock_upsert.assert_called_once()

    # Simulate container restart with stale OS env overriding .env
    object.__setattr__(settings, "ollama_base_url", "http://192.168.50.8:11434")
    object.__setattr__(settings, "llm_models", {"ollama": "qwen2.5:1.5b"})
    object.__setattr__(settings, "embedding_model", "nomic-embed-text")
    os.environ["OLLAMA_BASE_URL"] = "http://192.168.50.8:11434"

    get_res = await client.get("/api/v1/config/settings")
    assert get_res.status_code == 200
    assert get_res.headers.get("cache-control") == "no-store"
    data = get_res.json()
    assert data["ollama_base_url"] == "http://192.168.50.7:11434"
    assert data["ollama_model"] == "llama3.2:3b"
    assert data["embedding_model"] == "all-minilm:33m"
    assert settings.ollama_base_url == "http://192.168.50.7:11434"


@pytest.mark.asyncio
async def test_pihole_settings_persist_across_restart(
    client: AsyncClient, clean_app_settings
):
    """PUT /api/v1/config/pihole persists Pi-hole URLs across simulated restarts."""
    token = create_access_token(data={"sub": "admin"})
    headers = {"Authorization": f"Bearer {token}"}

    with patch("app.api.v1.config.upsert_env_file"):
        res = await client.put(
            "/api/v1/config/pihole",
            headers=headers,
            json={
                "pihole_url": "http://192.168.50.10:80",
                "pihole_password": "secret-password",
                "pihole_url_2": "http://192.168.50.11:80",
                "pihole_password_2": None,
            },
        )
    assert res.status_code == 200

    # Simulate restart with stale in-memory values
    object.__setattr__(settings, "pihole_url", "http://old-pihole:80")
    object.__setattr__(settings, "pihole_url_2", None)
    await load_persisted_settings(clean_app_settings)

    assert settings.pihole_url == "http://192.168.50.10:80"
    assert settings.pihole_url_2 == "http://192.168.50.11:80"
    assert settings.pihole_password == "secret-password"


@pytest.mark.asyncio
async def test_ollama_provider_picks_up_runtime_url_and_model(clean_app_settings):
    """Existing OllamaProvider instances refresh base_url and model when settings change."""
    object.__setattr__(settings, "ollama_base_url", "http://192.168.50.8:11434")
    object.__setattr__(settings, "llm_models", {"ollama": "qwen2.5:1.5b"})

    provider = OllamaProvider()
    assert provider.base_url == "http://192.168.50.8:11434"
    assert provider.model == "qwen2.5:1.5b"

    # Update settings at runtime
    object.__setattr__(settings, "ollama_base_url", "http://192.168.50.7:11434")
    object.__setattr__(settings, "llm_models", {"ollama": "llama3.2:3b"})

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.content = (
        b'{"response": "{\\"category\\": \\"Legitimate\\", \\"confidence\\": 95, \\"reasoning\\": \\"ok\\"}"}'
    )
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await provider.classify("example.com")

    assert provider.base_url == "http://192.168.50.7:11434"
    assert str(provider.client.base_url).rstrip("/") == "http://192.168.50.7:11434"
    assert provider.model == "llama3.2:3b"
    assert result.model == "llama3.2:3b"
    await provider.close()
