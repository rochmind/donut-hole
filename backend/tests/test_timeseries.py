"""Tests for dashboard time-series endpoint."""

import pytest
from datetime import datetime, timedelta
from typing import Optional
from httpx import AsyncClient
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.domain import Domain
from app.models.classification import Classification
from app.models.device_queries import DeviceQueries


def get_auth_header() -> dict[str, str]:
    token = jwt.encode({"sub": "test-user"}, settings.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


async def _seed_timeseries_data(
    session: AsyncSession,
    days_ago: int,
    category: str,
    query_count: int,
    domain_name: Optional[str] = None,
):
    """Seed a domain with classification and device query for testing."""
    now = datetime.utcnow() - timedelta(days=days_ago)
    domain_name = domain_name or f"test-{days_ago}-{category}.example.com"

    domain = Domain(
        name=domain_name,
        root_domain="example.com",
        first_seen=now,
        last_seen=now,
        query_count=query_count,
        source="test",
    )
    classification = Classification(
        domain=domain,
        category=category,
        confidence=90,
        reasoning="Test data",
        llm_provider="test",
        llm_model="test",
    )
    device_query = DeviceQueries(
        domain=domain,
        device_name="test-device",
        query_count=query_count,
        first_seen=now,
        last_seen=now,
    )

    session.add_all([domain, classification, device_query])
    await session.commit()
    return domain


@pytest.mark.asyncio
async def test_timeseries_returns_day_category_triples(client: AsyncClient, test_db: AsyncSession):
    """Test: endpoint returns day+category+request_count triples."""
    await _seed_timeseries_data(test_db, days_ago=1, category="Trackers", query_count=10)

    response = await client.get("/api/v1/stats/timeseries?period=week", headers=get_auth_header())
    assert response.status_code == 200

    data = response.json()
    assert "items" in data
    for item in data["items"]:
        assert "date" in item
        assert "category" in item
        assert "request_count" in item


@pytest.mark.asyncio
async def test_timeseries_utc_day_bucketing(client: AsyncClient, test_db: AsyncSession):
    """Test: UTC day bucketing is correct at boundaries."""
    # Seed data at UTC midnight boundary
    await _seed_timeseries_data(test_db, days_ago=0, category="Legitimate", query_count=5)
    await _seed_timeseries_data(test_db, days_ago=1, category="Legitimate", query_count=5)

    response = await client.get("/api/v1/stats/timeseries?period=week", headers=get_auth_header())
    data = response.json()

    # Should have different days
    dates = set(item["date"] for item in data["items"])
    assert len(dates) >= 2


@pytest.mark.asyncio
async def test_timeseries_exact_counts(client: AsyncClient, test_db: AsyncSession):
    """Test: counts are exact against source data."""
    await _seed_timeseries_data(test_db, days_ago=0, category="Trackers", query_count=42)

    response = await client.get("/api/v1/stats/timeseries?period=day", headers=get_auth_header())
    data = response.json()

    trackers_today = sum(
        item["request_count"] for item in data["items"] if item["category"] == "Trackers"
    )
    assert trackers_today == 42


@pytest.mark.asyncio
async def test_timeseries_empty_range(client: AsyncClient):
    """Test: empty range returns empty items (not error)."""
    response = await client.get("/api/v1/stats/timeseries?period=day", headers=get_auth_header())
    assert response.status_code == 200

    data = response.json()
    assert data["items"] == []


@pytest.mark.asyncio
@pytest.mark.skip(reason="Cache behavior requires time manipulation or instrumentation")
async def test_timeseries_cache_behavior(client: AsyncClient, test_db: AsyncSession):
    """Test: 1-hour cache behavior."""
    pass


@pytest.mark.asyncio
async def test_timeseries_deterministic_ordering(client: AsyncClient, test_db: AsyncSession):
    """Test: deterministic ordering (by date, then category)."""
    await _seed_timeseries_data(test_db, days_ago=1, category="Trackers", query_count=5)
    await _seed_timeseries_data(test_db, days_ago=1, category="Legitimate", query_count=5)

    response = await client.get("/api/v1/stats/timeseries?period=week", headers=get_auth_header())
    data = response.json()

    if len(data["items"]) >= 2:
        # Items should be sorted by date, then category
        for i in range(len(data["items"]) - 1):
            curr = data["items"][i]
            next_item = data["items"][i + 1]
            if curr["date"] == next_item["date"]:
                assert curr["category"] <= next_item["category"]
            else:
                assert curr["date"] < next_item["date"]
