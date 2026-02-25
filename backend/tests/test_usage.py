import pytest
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete

from app.models.llm_usage import LLMUsage


async def seed_usage_entries(test_db):
    await test_db.execute(delete(LLMUsage))
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    entries = [
        LLMUsage(
            provider="openai",
            model="gpt-4o",
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
            input_cost=0.15,
            output_cost=0.2,
            total_cost=0.35,
            domain_count=3,
            created_at=now,
        ),
        LLMUsage(
            provider="anthropic",
            model="claude-3",
            input_tokens=4,
            output_tokens=4,
            total_tokens=8,
            input_cost=0.03,
            output_cost=0.07,
            total_cost=0.1,
            created_at=now - timedelta(minutes=2),
        ),
        LLMUsage(
            provider="openai",
            model="gpt-3.5",
            input_tokens=12,
            output_tokens=8,
            total_tokens=20,
            input_cost=0.1,
            output_cost=0.15,
            total_cost=0.25,
            domain_count=2,
            created_at=now - timedelta(minutes=5),
        ),
    ]
    test_db.add_all(entries)
    await test_db.commit()
    return entries


@pytest.mark.asyncio
async def test_get_usage_list_and_filters(client, test_db, monkeypatch):
    entries = await seed_usage_entries(test_db)

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get("/api/v1/usage")
    assert response.status_code == 200
    payload = response.json()

    assert payload["total"] == 3
    assert payload["limit"] == 100
    assert payload["offset"] == 0
    assert payload["items"][0]["model"] == entries[0].model

    filtered = await client.get(
        "/api/v1/usage",
        params={"provider": "openai", "limit": 1, "offset": 0},
    )
    filtered_data = filtered.json()
    assert filtered_data["total"] == 2
    assert len(filtered_data["items"]) == 1
    assert filtered_data["items"][0]["model"] == entries[0].model

    offset_data = await client.get(
        "/api/v1/usage",
        params={"provider": "openai", "limit": 1, "offset": 1},
    )
    offset_payload = offset_data.json()
    assert offset_payload["total"] == 2
    assert offset_payload["items"][0]["model"] == entries[2].model


@pytest.mark.asyncio
async def test_usage_response_includes_domain_count(client, test_db, monkeypatch):
    entries = await seed_usage_entries(test_db)

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get("/api/v1/usage")
    assert response.status_code == 200
    payload = response.json()
    items = payload["items"]

    assert items[0]["domain_count"] == entries[0].domain_count
    assert items[1]["domain_count"] == 1
    assert items[2]["domain_count"] == entries[2].domain_count


@pytest.mark.asyncio
async def test_get_usage_summary(client, test_db, monkeypatch):
    await seed_usage_entries(test_db)

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get("/api/v1/usage/summary")
    assert response.status_code == 200
    summary = response.json()

    assert summary["total_requests"] == 3
    assert summary["total_tokens"] == 43
    assert summary["total_cost"] == pytest.approx(0.7)

    provider_map = {entry["provider"]: entry for entry in summary["by_provider"]}
    assert provider_map["openai"]["count"] == 2
    assert provider_map["openai"]["cost"] == pytest.approx(0.6)
    assert provider_map["anthropic"]["tokens"] == 8

    model_map = {(entry["model"], entry["provider"]): entry for entry in summary["by_model"]}
    assert model_map[("gpt-4o", "openai")]["count"] == 1
    assert model_map[("gpt-3.5", "openai")]["cost"] == pytest.approx(0.25)


@pytest.mark.asyncio
async def test_get_usage_empty_page_results(client, test_db, monkeypatch):
    await seed_usage_entries(test_db)

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get("/api/v1/usage", params={"offset": 10, "limit": 5})
    payload = response.json()
    assert payload["total"] == 3
    assert payload["items"] == []


@pytest.mark.asyncio
async def test_get_usage_filter_by_provider_and_model(client, test_db, monkeypatch):
    entries = await seed_usage_entries(test_db)

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get(
        "/api/v1/usage", params={"provider": "openai", "model": entries[2].model}
    )
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["model"] == entries[2].model


@pytest.mark.asyncio
async def test_get_usage_summary_empty(client, test_db, monkeypatch):
    await test_db.execute(delete(LLMUsage))
    await test_db.commit()

    async def _override_get_db():
        yield test_db

    monkeypatch.setattr("app.api.v1.usage.get_db", _override_get_db)

    response = await client.get("/api/v1/usage/summary")
    payload = response.json()
    assert payload["total_requests"] == 0
    assert payload["total_cost"] == 0
    assert payload["total_tokens"] == 0
    assert payload["by_provider"] == []
    assert payload["by_model"] == []
