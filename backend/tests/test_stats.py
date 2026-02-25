"""Tests for stats API."""

from datetime import datetime, timezone

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete

from app.core.auth import create_access_token
from app.main import app
from app.models.classification import Classification
from app.models.decision import Decision
from app.models.device_queries import DeviceQueries
from app.models.domain import Domain


def get_auth_header():
    token = create_access_token(data={"sub": "admin"})
    return {"Authorization": f"Bearer {token}"}


async def _clear_stats_tables(session) -> None:
    await session.execute(delete(DeviceQueries))
    await session.execute(delete(Classification))
    await session.execute(delete(Decision))
    await session.execute(delete(Domain))
    await session.commit()


async def _create_domain_record(session, name: str, *, category: str | None, action: str | None):
    timestamp = datetime.now(timezone.utc)
    domain = Domain(
        name=name,
        root_domain="example.com",
        first_seen=timestamp,
        last_seen=timestamp,
        query_count=1,
        query_trend="stable",
        source="test-suite",
    )
    session.add(domain)
    await session.flush()

    if category:
        classification = Classification(
            domain_id=domain.id,
            category=category,
            confidence=90,
            reasoning="seeded",
            llm_provider="openai",
            llm_model="gpt-4o",
        )
        session.add(classification)

    if action:
        session.add(Decision(domain_id=domain.id, action=action))

    return domain


async def _add_device_query(session, domain_id, *, device_name: str, query_count: int):
    timestamp = datetime.now(timezone.utc)
    session.add(
        DeviceQueries(
            domain_id=domain_id,
            device_name=device_name,
            query_count=query_count,
            first_seen=timestamp,
            last_seen=timestamp,
        )
    )


async def _seed_stats_data(session) -> None:
    primary = await _create_domain_record(
        session,
        "stats-tested.example",
        category="AD_TRACKING",
        action="block",
    )
    await _create_domain_record(session, "stats-pending.example", category=None, action=None)
    await _add_device_query(session, primary.id, device_name="stats-device", query_count=5)
    await session.commit()


@pytest.mark.asyncio
async def test_get_stats_unauthorized():
    """Test getting stats without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats")
    assert response.status_code in [401, 400]  # May return 400 for OPTIONS


@pytest.mark.asyncio
async def test_get_stats_success():
    """Test getting stats with authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats", headers=get_auth_header())
    assert response.status_code == 200
    data = response.json()
    # Should contain various stats
    assert isinstance(data, dict)


@pytest.mark.asyncio
async def test_get_stats_summary():
    """Test getting stats summary."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats/summary", headers=get_auth_header())
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_stats_by_category():
    """Test getting stats by category."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats/by-category", headers=get_auth_header())
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_stats_by_decision():
    """Test getting stats by decision."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats/by-decision", headers=get_auth_header())
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_stats_by_device():
    """Test getting stats by device."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats/by-device", headers=get_auth_header())
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_stats_timeline():
    """Test getting stats timeline."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/stats/timeline?period=day", headers=get_auth_header())
    assert response.status_code == 200
    assert response.json().get("period") == "day"


@pytest.mark.asyncio
async def test_get_stats_invalid_period():
    """Test getting stats with invalid period."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/stats/timeline?period=invalid", headers=get_auth_header()
        )
    assert response.status_code in [200, 400, 422]


@pytest.mark.asyncio
async def test_stats_endpoint_reflects_aggregations(client: AsyncClient, test_db) -> None:
    await _clear_stats_tables(test_db)
    await _seed_stats_data(test_db)
    response = await client.get("/api/v1/stats", headers=get_auth_header())
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_domains"] == 2
    assert payload["pending_review"] == 1
    assert payload["pending_analysis"] == 1
    assert payload["by_category"]["AD_TRACKING"] == 1
    assert payload["by_decision"]["block"] == 1
    assert payload["top_devices"][0]["device_name"] == "stats-device"
    assert payload["top_devices"][0]["query_count"] == 5
    assert payload["top_devices"][0]["unique_domains"] == 1


@pytest.mark.asyncio
async def test_stats_summary_counts_pending(client: AsyncClient, test_db) -> None:
    await _clear_stats_tables(test_db)
    await _seed_stats_data(test_db)
    response = await client.get("/api/v1/stats/summary", headers=get_auth_header())
    assert response.status_code == 200
    assert response.json() == {"total_domains": 2, "pending_review": 1}


@pytest.mark.asyncio
async def test_stats_by_category_items(client: AsyncClient, test_db) -> None:
    await _clear_stats_tables(test_db)
    await _seed_stats_data(test_db)
    response = await client.get("/api/v1/stats/by-category", headers=get_auth_header())
    items = response.json()["items"]
    assert items == [{"category": "AD_TRACKING", "count": 1}]


@pytest.mark.asyncio
async def test_stats_by_decision_items(client: AsyncClient, test_db) -> None:
    await _clear_stats_tables(test_db)
    await _seed_stats_data(test_db)
    response = await client.get("/api/v1/stats/by-decision", headers=get_auth_header())
    items = response.json()["items"]
    assert items == [{"action": "block", "count": 1}]


@pytest.mark.asyncio
async def test_stats_by_device_items(client: AsyncClient, test_db) -> None:
    await _clear_stats_tables(test_db)
    await _seed_stats_data(test_db)
    response = await client.get("/api/v1/stats/by-device", headers=get_auth_header())
    items = response.json()["items"]
    assert items[0]["device_name"] == "stats-device"
    assert items[0]["query_count"] == 5
    assert items[0]["unique_domains"] == 1
