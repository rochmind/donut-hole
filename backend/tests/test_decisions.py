"""Tests for decisions API."""

from datetime import datetime, timezone

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete, select

from app.core.auth import create_access_token
from app.main import app
from app.models.decision import Decision
from app.models.domain import Domain


def get_auth_header():
    token = create_access_token(data={"sub": "admin"})
    return {"Authorization": f"Bearer {token}"}


async def _create_domain(test_db, name: str, action: str | None = None) -> Domain:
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
    test_db.add(domain)
    await test_db.flush()

    if action:
        decision = Decision(domain_id=domain.id, action=action)
        test_db.add(decision)

    await test_db.commit()
    return domain


async def _clear_decisions(test_db):
    await test_db.execute(delete(Decision))
    await test_db.execute(delete(Domain))
    await test_db.commit()


@pytest.mark.asyncio
async def test_get_decisions_unauthorized():
    """Test getting decisions without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/decisions")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_decisions_success():
    """Test getting decisions with authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/decisions", headers=get_auth_header())
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "pagination" in data


@pytest.mark.asyncio
async def test_get_decisions_with_action_filter():
    """Test getting decisions filtered by action."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/decisions?action=block", headers=get_auth_header())
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_decisions_action_filter_combines_with_results(client, test_db):
    """Filtering by a supported action only returns matching decisions."""
    block_domain = await _create_domain(test_db, "decisions.filter.block", action="block")
    await _create_domain(test_db, "decisions.filter.allow", action="allow")
    try:
        response = await client.get("/api/v1/decisions?action=block", headers=get_auth_header())
        assert response.status_code == 200
        items = response.json()["items"]
        assert items
        assert all(item["action"] == "block" for item in items)
        assert str(block_domain.id) in {item["domain_id"] for item in items}
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_list_decisions_pagination_controls_page_counts(client, test_db):
    """Ensure pagination math and offsets are respected."""
    await _create_domain(test_db, "decisions.page.one", action="block")
    await _create_domain(test_db, "decisions.page.two", action="approve")
    await _create_domain(test_db, "decisions.page.three", action="skip")
    try:
        response = await client.get("/api/v1/decisions?page=2&limit=1", headers=get_auth_header())
        payload = response.json()
        assert payload["pagination"]["page"] == 2
        assert payload["pagination"]["limit"] == 1
        assert payload["pagination"]["total"] >= 3
        assert len(payload["items"]) == 1
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_pending_decisions_exclude_decided_domains(client, test_db):
    """Pending endpoint ignores domains that already have decisions."""
    decided = await _create_domain(test_db, "decisions.pending.decided", action="block")
    pending = await _create_domain(test_db, "decisions.pending.open")
    try:
        response = await client.get("/api/v1/decisions/pending", headers=get_auth_header())
        items = response.json()["items"]
        ids = {item["domain_id"] for item in items}
        assert str(decided.id) not in ids
        assert str(pending.id) in ids
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_get_pending_decisions():
    """Test getting pending decisions (no decision yet)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/decisions/pending", headers=get_auth_header())
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_create_decision_unauthorized():
    """Test creating decision without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": "00000000-0000-0000-0000-000000000001", "action": "block"},
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_decision_invalid_domain():
    """Test creating decision for non-existent domain."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": "00000000-0000-0000-0000-000000000999", "action": "block"},
            headers=get_auth_header(),
        )
    assert response.status_code in [404, 422]


@pytest.mark.asyncio
async def test_create_decision_invalid_action():
    """Test creating decision with invalid action."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": "00000000-0000-0000-0000-000000000001", "action": "invalid_action"},
            headers=get_auth_header(),
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_decision_missing_field():
    """Test creating decision with missing required field."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": "00000000-0000-0000-0000-000000000001"},
            headers=get_auth_header(),
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_decision_invalid_uuid():
    """Test creating decision with invalid UUID."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": "not-a-uuid", "action": "block"},
            headers=get_auth_header(),
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_delete_decision_unauthorized():
    """Test deleting decision without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.delete("/api/v1/decisions/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_delete_decision_not_found():
    """Test deleting non-existent decision."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.delete(
            "/api/v1/decisions/00000000-0000-0000-0000-000000000999", headers=get_auth_header()
        )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_decision_invalid_uuid_format(client):
    """Ensure delete rejects invalid UUID formats."""
    response = await client.delete("/api/v1/decisions/not-a-uuid", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_decisions_includes_existing(client, test_db):
    """Ensure the list endpoint returns persisted decisions."""
    domain = await _create_domain(test_db, "decisions.list.test", action="block")
    try:
        response = await client.get("/api/v1/decisions", headers=get_auth_header())
        assert response.status_code == 200
        items = response.json()["items"]
        assert any(item["domain_id"] == str(domain.id) for item in items)
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_pending_decisions_contains_domain(client, test_db):
    """Verify pending decisions lists domains without a decision."""
    domain = await _create_domain(test_db, "decisions.pending.test")
    try:
        response = await client.get("/api/v1/decisions/pending", headers=get_auth_header())
        assert response.status_code == 200
        items = response.json()["items"]
        assert any(
            item["domain_id"] == str(domain.id) and item["action"] == "pending" for item in items
        )
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_create_decision_success(client, test_db):
    """Test creating a decision for an existing domain."""
    domain = await _create_domain(test_db, "decisions.create.test")
    try:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": str(domain.id), "action": "block"},
            headers=get_auth_header(),
        )
        assert response.status_code == 201
        assert response.json()["action"] == "block"
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_create_decision_updates_existing(client, test_db):
    """Test POST updates decisions when one already exists."""
    domain = await _create_domain(test_db, "decisions.update.test", action="block")
    try:
        response = await client.post(
            "/api/v1/decisions",
            json={"domain_id": str(domain.id), "action": "approve"},
            headers=get_auth_header(),
        )
        assert response.status_code == 201
        assert response.json()["action"] == "approve"
    finally:
        await _clear_decisions(test_db)


@pytest.mark.asyncio
async def test_delete_decision_success(client, test_db):
    """Test deleting a decision removes the entry."""
    domain = await _create_domain(test_db, "decisions.delete.test", action="block")
    query = select(Decision).where(Decision.domain_id == domain.id)
    decision = (await test_db.execute(query)).scalar_one()
    try:
        response = await client.delete(
            f"/api/v1/decisions/{decision.id}",
            headers=get_auth_header(),
        )
        assert response.status_code == 204
    finally:
        await _clear_decisions(test_db)
