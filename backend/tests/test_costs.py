"""Tests for the cost history endpoint."""

from datetime import date, datetime, timezone
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import delete

from app.api.v1.costs import _normalize_period
from app.core.auth import create_access_token
from app.main import app
from app.models.llm_usage import LLMUsage


def get_auth_header() -> dict[str, str]:
    token = create_access_token(data={"sub": "admin"})
    return {"Authorization": f"Bearer {token}"}


async def _insert_usage(session, **kwargs) -> None:
    record = LLMUsage(
        provider=kwargs.get("provider", "openrouter"),
        model=kwargs.get("model", "gpt-4o-mini"),
        input_tokens=kwargs.get("input_tokens", 0),
        output_tokens=kwargs.get("output_tokens", 0),
        total_tokens=kwargs.get("total_tokens", 0),
        input_cost=kwargs.get("input_cost", 0.0),
        output_cost=kwargs.get("output_cost", 0.0),
        total_cost=kwargs.get("total_cost", 0.0),
        created_at=kwargs.get("created_at"),
        domain_id=kwargs.get("domain_id"),
    )
    session.add(record)


async def _clear_usage(session) -> None:
    await session.execute(delete(LLMUsage))
    await session.commit()


@pytest.mark.asyncio
async def test_cost_history_filters_by_date(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    today = datetime(2026, 1, 10, tzinfo=timezone.utc)
    await _insert_usage(
        test_db,
        created_at=datetime(2025, 12, 31, tzinfo=timezone.utc),
        total_cost=2.3,
    )
    await _insert_usage(
        test_db,
        created_at=today,
        total_cost=7.5,
    )
    await _insert_usage(
        test_db,
        created_at=datetime(2026, 1, 25, tzinfo=timezone.utc),
        total_cost=4.2,
    )
    await test_db.commit()

    response = await client.get(
        "/api/v1/costs/history?start=2026-01-01&end=2026-01-20",
        headers=get_auth_header(),
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["date"] == "2026-01-10"


@pytest.mark.asyncio
async def test_cost_history_aggregates_provider_and_model(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    base = datetime(2026, 2, 1, tzinfo=timezone.utc)
    await _insert_usage(
        test_db,
        provider="openrouter",
        model="gpt-4o-mini",
        total_tokens=50000,
        total_cost=10.5,
        created_at=base,
    )
    await _insert_usage(
        test_db,
        provider="openrouter",
        model="claude-3",
        total_tokens=15000,
        total_cost=4.75,
        created_at=base,
    )
    await test_db.commit()

    response = await client.get("/api/v1/costs/history", headers=get_auth_header())

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_cost"] == pytest.approx(15.25)
    item = payload["items"][0]
    provider_entries = [p["provider"] for p in item["by_provider"]]
    assert "openrouter" in provider_entries
    assert len(item["by_model"]) == 2


@pytest.mark.asyncio
async def test_cost_history_returns_empty_shape(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    response = await client.get("/api/v1/costs/history", headers=get_auth_header())

    assert response.status_code == 200
    payload = response.json()
    assert payload["items"] == []
    assert payload["total_cost"] == 0
    assert payload["period"]["start"] is None


def test_normalize_period_variants() -> None:
    today = datetime(2026, 1, 10, tzinfo=timezone.utc)
    assert _normalize_period(None) == ""
    assert _normalize_period(date(2026, 1, 1)) == "2026-01-01"
    assert _normalize_period(today) == "2026-01-10"
    assert _normalize_period("2026-01-01T12:00:00") == "2026-01-01T12:00:00"


@pytest.mark.asyncio
async def test_cost_history_filters_by_domain(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    shared_time = datetime(2026, 1, 5, tzinfo=timezone.utc)
    domain_a = uuid.uuid4()
    domain_b = uuid.uuid4()
    await _insert_usage(
        test_db,
        created_at=shared_time,
        total_cost=1.1,
        domain_id=domain_a,
    )
    await _insert_usage(
        test_db,
        created_at=shared_time,
        total_cost=2.2,
        domain_id=domain_b,
    )
    await test_db.commit()

    response = await client.get(
        f"/api/v1/costs/history?domain_id={domain_a}",
        headers=get_auth_header(),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_cost"] == pytest.approx(1.1)
    assert len(payload["items"]) == 1


@pytest.mark.asyncio
async def test_cost_history_period_bounds(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    early = datetime(2026, 1, 1, tzinfo=timezone.utc)
    later = datetime(2026, 1, 10, tzinfo=timezone.utc)
    await _insert_usage(
        test_db,
        created_at=early,
        total_cost=3.0,
    )
    await _insert_usage(
        test_db,
        created_at=later,
        total_cost=2.0,
    )
    await test_db.commit()

    response = await client.get("/api/v1/costs/history", headers=get_auth_header())
    assert response.status_code == 200
    payload = response.json()
    assert payload["period"]["start"] == "2026-01-01"
    assert payload["period"]["end"] == "2026-01-10"
    assert payload["total_cost"] == pytest.approx(5.0)


@pytest.mark.asyncio
async def test_cost_history_period_parameters_reflected(client: AsyncClient, test_db) -> None:
    await _clear_usage(test_db)
    entry_time = datetime(2026, 1, 6, tzinfo=timezone.utc)
    await _insert_usage(
        test_db,
        created_at=entry_time,
        total_cost=2.0,
        provider="openai",
        model="gpt-4",
    )
    await test_db.commit()

    response = await client.get(
        "/api/v1/costs/history?start=2026-01-05&end=2026-01-08", headers=get_auth_header()
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["period"]["start"] == "2026-01-05"
    assert payload["period"]["end"] == "2026-01-08"
    assert payload["total_cost"] == pytest.approx(2.0)
    assert payload["items"]


@pytest.mark.asyncio
async def test_cost_history_returns_requested_bounds_with_no_data(
    client: AsyncClient, test_db
) -> None:
    await _clear_usage(test_db)

    response = await client.get(
        "/api/v1/costs/history?start=2026-03-01&end=2026-03-05", headers=get_auth_header()
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["items"] == []
    assert payload["period"]["start"] == "2026-03-01"
    assert payload["period"]["end"] == "2026-03-05"
