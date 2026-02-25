"""Tests for domains API."""

from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete, select

from app.core.auth import create_access_token
from app.main import app
from app.models.classification import Classification
from app.models.decision import Decision
from app.models.device_queries import DeviceQueries
from app.models.domain import Domain
from app.models.query_timeline import QueryTimeline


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


async def _clear_domains(test_db) -> None:
    await test_db.execute(delete(Decision))
    await test_db.execute(delete(Domain))
    await test_db.commit()


@pytest.mark.asyncio
async def test_get_domains_unauthorized():
    """Test getting domains without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_domains_success():
    """Test getting domains with authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains", headers=get_auth_header())
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "pagination" in data


@pytest.mark.asyncio
async def test_get_domains_with_pagination():
    """Test getting domains with pagination."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains?page=1&limit=10", headers=get_auth_header())
    assert response.status_code == 200
    data = response.json()
    assert data["pagination"]["page"] == 1
    assert data["pagination"]["limit"] == 10


@pytest.mark.asyncio
async def test_get_domains_with_category_filter():
    """Test getting domains filtered by category."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?category=AD_TRACKING", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_multiple_categories_filter():
    """Test getting domains filtered by multiple categories."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?category=AD_TRACKING,TRACKING", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_invalid_category_filter():
    """Test getting domains with unknown category value."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?category=NOT_A_REAL_CATEGORY", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_invalid_pagination():
    """Test getting domains with invalid pagination params."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains?page=-1&limit=0", headers=get_auth_header())
    # Should either accept or reject gracefully
    assert response.status_code in [200, 422, 400]


@pytest.mark.asyncio
async def test_get_domains_with_sort():
    """Test getting domains with sorting."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?sort=query_count&order=desc", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_category_sort():
    """Test getting domains sorted by category."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?sort=category&order=asc", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_confidence_sort():
    """Test getting domains sorted by classification confidence."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?sort=confidence&order=desc", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_last_seen_sort():
    """Test getting domains sorted by last seen timestamp."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?sort=last_seen&order=asc", headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_with_first_seen_sort(client):
    """Test getting domains sorted by first seen timestamp."""
    response = await client.get(
        "/api/v1/domains?sort=first_seen&order=asc", headers=get_auth_header()
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_domains_invalid_sort_field():
    """Test getting domains with invalid sort field."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains?sort=invalid_field", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_invalid_sort_order():
    """Test getting domains with invalid sort order."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains?sort=name&order=sideways", headers=get_auth_header()
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_status_blocked(client, test_db):
    """Test status filtering returns blocked entries."""
    domain = await _create_domain(test_db, "blocked-filter.test", action="block")
    try:
        response = await client.get("/api/v1/domains?status=blocked", headers=get_auth_header())
        assert response.status_code == 200
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_domains_status_allowed(client, test_db):
    """Allowed status returns only explicit allow decisions."""
    allowed = await _create_domain(test_db, "allowed-filter.test", action="allow")
    await _create_domain(test_db, "blocked-in-allowed-filter.test", action="block")
    await _create_domain(test_db, "approved-in-allowed-filter.test", action="approve")
    try:
        response = await client.get("/api/v1/domains?status=allowed", headers=get_auth_header())
        assert response.status_code == 200
        payload = response.json()
        returned_ids = {item["id"] for item in payload["items"]}
        assert str(allowed.id) in returned_ids
        assert all(item.get("decision", {}).get("action") == "allow" for item in payload["items"])
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_domains_status_pending(client, test_db):
    """Pending status returns domains without decisions."""
    domain = await _create_domain(test_db, "status.pending.test")
    try:
        response = await client.get("/api/v1/domains?status=pending", headers=get_auth_header())
        assert response.status_code == 200
        payload = response.json()
        assert any(item["id"] == str(domain.id) for item in payload["items"])
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_domains_search_validation(client):
    """Test search query validation rejects empty values."""
    response = await client.get("/api/v1/domains?search=   ", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_search_case_insensitive(client, test_db):
    """Test search performs case-insensitive partial matches."""
    domain = await _create_domain(test_db, "CaseFilterTest.local")
    try:
        response = await client.get(
            "/api/v1/domains?search=CASEFILTERTEST", headers=get_auth_header()
        )
        assert response.status_code == 200
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_bulk_decision_invalid_action(client):
    """Test bulk decision rejects unsupported actions."""
    response = await client.post(
        "/api/v1/domains/bulk-decision",
        json={"domain_ids": ["00000000-0000-0000-0000-000000000001"], "action": "delete"},
        headers=get_auth_header(),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_bulk_decision_empty_ids(client):
    """Test bulk decision rejects empty domain list."""
    response = await client.post(
        "/api/v1/domains/bulk-decision",
        json={"domain_ids": [], "action": "block"},
        headers=get_auth_header(),
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_bulk_decision_success(client, test_db):
    """Test bulk decision applies valid payloads."""
    domain = await _create_domain(test_db, "bulk-decision.example")
    try:
        response = await client.post(
            "/api/v1/domains/bulk-decision",
            json={"domain_ids": [str(domain.id)], "action": "allow"},
            headers=get_auth_header(),
        )
        assert response.status_code == 200
        assert response.json()["updated"] == 1
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_bulk_decision_updates_existing_decisions(client, test_db):
    """Applying a bulk decision should update existing decisions."""
    domain_a = await _create_domain(test_db, "bulk-update.a", action="block")
    domain_b = await _create_domain(test_db, "bulk-update.b", action="allow")
    try:
        response = await client.post(
            "/api/v1/domains/bulk-decision",
            json={"domain_ids": [str(domain_a.id), str(domain_b.id)], "action": "allow"},
            headers=get_auth_header(),
        )
        assert response.status_code == 200
        assert response.json()["updated"] == 2
        decisions = (
            (
                await test_db.execute(
                    select(Decision).where(Decision.domain_id.in_([domain_a.id, domain_b.id]))
                )
            )
            .scalars()
            .all()
        )
        assert all(decision.action == "allow" for decision in decisions)
    finally:
        await test_db.execute(delete(Classification))
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_single_domain_unauthorized():
    """Test getting single domain without auth."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_single_domain_not_found():
    """Test getting non-existent domain."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains/00000000-0000-0000-0000-000000000999", headers=get_auth_header()
        )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_single_domain_invalid_uuid():
    """Test getting domain with invalid UUID format."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains/not-a-uuid", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_domain_stats():
    """Test getting domain statistics."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains/stats", headers=get_auth_header())
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "by_category" in data
        assert "by_decision" in data


@pytest.mark.asyncio
async def test_domain_stats_reflects_classification_and_decisions(client, test_db):
    """Stats should report counts for classifications and decisions."""
    domain = await _create_domain(test_db, "stats.data.domain", action="block")
    classification = Classification(
        domain_id=domain.id,
        category="Tracker",
        confidence=88,
        reasoning="Reason",
        llm_provider="openai",
        llm_model="gpt-4",
    )
    test_db.add(classification)
    await test_db.commit()
    response = await client.get("/api/v1/domains/stats", headers=get_auth_header())
    payload = response.json()
    assert payload["by_category"].get("Tracker") == 1
    assert payload["by_decision"].get("block") == 1
    await test_db.execute(delete(Classification))
    await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_ingest_domains_success(client, monkeypatch):
    """Test the ingest endpoint returns counts from the service."""

    class StubService:
        async def ingest_domains(self, db, from_time=None):
            return {"imported": 4}

        async def analyze_pending_domains(self, db):
            return 2

    monkeypatch.setattr("app.api.v1.domains.DomainIngestionService", StubService)
    response = await client.post("/api/v1/domains/ingest", headers=get_auth_header())
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 4
    assert payload["analyzed"] == 2


@pytest.mark.asyncio
async def test_ingest_domains_failure(client, monkeypatch):
    """Test the ingest endpoint handles service failures."""

    class FailingService:
        async def ingest_domains(self, db, from_time=None):
            raise RuntimeError("boom")

        async def analyze_pending_domains(self, db):
            return 0

    monkeypatch.setattr("app.api.v1.domains.DomainIngestionService", FailingService)
    response = await client.post("/api/v1/domains/ingest", headers=get_auth_header())
    assert response.status_code == 500


@pytest.mark.asyncio
async def test_analyze_all_domains_success(client, monkeypatch):
    """Test the analyze endpoint returns the analyzed count."""

    class AnalyzeService:
        async def analyze_pending_domains(self, db):
            return 7

    monkeypatch.setattr("app.api.v1.domains.DomainIngestionService", AnalyzeService)
    response = await client.post("/api/v1/domains/analyze", headers=get_auth_header())
    assert response.status_code == 200
    assert response.json()["analyzed"] == 7


@pytest.mark.asyncio
async def test_analyze_all_domains_failure(client, monkeypatch):
    """Test the analyze endpoint surfaces service errors."""

    class AnalyzeService:
        async def analyze_pending_domains(self, db):
            raise RuntimeError("failed")

    monkeypatch.setattr("app.api.v1.domains.DomainIngestionService", AnalyzeService)
    response = await client.post("/api/v1/domains/analyze", headers=get_auth_header())
    assert response.status_code == 500


@pytest.mark.asyncio
async def test_get_domains_status_invalid(client):
    """Test that unknown status values are rejected."""
    response = await client.get("/api/v1/domains?status=unsupported", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_category_empty(client):
    """Test that blank categories are rejected."""
    response = await client.get("/api/v1/domains?category=,,,", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_search_too_long(client):
    """Test search validation for overly long input."""
    long_search = "a" * 260
    response = await client.get(f"/api/v1/domains?search={long_search}", headers=get_auth_header())
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_domains_group_root(client, test_db):
    """Test grouping by root domain returns group data."""
    domain = await _create_domain(test_db, "grouping.domain.test")
    try:
        response = await client.get("/api/v1/domains?group=root", headers=get_auth_header())
        assert response.status_code == 200
        assert response.json().get("groups") is not None
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_domains_pagination_page_two(client, test_db):
    """Pagination should respect page/limit values."""
    await _create_domain(test_db, "pagination.one")
    await _create_domain(test_db, "pagination.two")
    try:
        response = await client.get("/api/v1/domains?page=2&limit=1", headers=get_auth_header())
        payload = response.json()
        assert payload["pagination"]["page"] == 2
        assert payload["pagination"]["limit"] == 1
        assert len(payload["items"]) == 1
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_single_domain_success(client, test_db):
    """Test fetching a single domain returns the stored resource."""
    domain = await _create_domain(test_db, "detail.domain.test")
    try:
        response = await client.get(f"/api/v1/domains/{domain.id}", headers=get_auth_header())
        payload = response.json()
        assert response.status_code == 200
        assert payload["id"] == str(domain.id)
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_single_domain_includes_enrichment(client, test_db):
    """Domain detail should include enrichment payloads."""
    domain = await _create_domain(test_db, "detail.enrichment.test", action="allow")
    await _create_domain(test_db, "detail.enrichment.similar.test")
    classification = Classification(
        domain_id=domain.id,
        category="Tracker",
        confidence=88,
        reasoning="Reason",
        llm_provider="test",
        llm_model="test-model",
    )
    test_db.add(classification)
    timestamp = datetime.now(timezone.utc)
    device_query = DeviceQueries(
        domain_id=domain.id,
        device_name="client-device",
        query_count=4,
        first_seen=timestamp,
        last_seen=timestamp,
    )
    timeline_hour = QueryTimeline(
        domain_id=domain.id,
        period_start=timestamp,
        period_type="hour",
        query_count=5,
    )
    timeline_day = QueryTimeline(
        domain_id=domain.id,
        period_start=timestamp - timedelta(days=1),
        period_type="day",
        query_count=12,
    )
    test_db.add_all([device_query, timeline_hour, timeline_day])
    await test_db.commit()
    try:
        response = await client.get(f"/api/v1/domains/{domain.id}", headers=get_auth_header())
        payload = response.json()
        assert response.status_code == 200
        assert payload["decision"]["decided_at"]
        assert isinstance(payload["similar_domains"], list)
        assert any(
            item["domain"] == "detail.enrichment.similar.test"
            for item in payload["similar_domains"]
        )
        assert payload["device_queries"][0]["device_name"] == "client-device"
        assert payload["query_timelines"][0]["period_type"] == "day"
        assert payload["query_timelines"][1]["period_type"] == "hour"
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_get_single_domain_empty_enrichment(client, test_db):
    """Domain detail should gracefully return empty enrichment arrays."""
    domain = await _create_domain(test_db, "detail.empty.enrichment.test")
    try:
        response = await client.get(f"/api/v1/domains/{domain.id}", headers=get_auth_header())
        payload = response.json()
        assert response.status_code == 200
        assert payload["similar_domains"] == []
        assert payload["device_queries"] == []
        assert payload["query_timelines"] == []
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_bulk_decision_missing_domain(client):
    """Test bulk decision surfaces missing domain IDs."""
    response = await client.post(
        "/api/v1/domains/bulk-decision",
        json={
            "domain_ids": ["00000000-0000-0000-0000-000000000123"],
            "action": "block",
        },
        headers=get_auth_header(),
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_domain_decision_new_and_update(client, test_db):
    """Test creating/update decision via the domain decision endpoint."""
    domain = await _create_domain(test_db, "domain-decision.test")
    try:
        create_response = await client.post(
            f"/api/v1/domains/{domain.id}/decision",
            json={"action": "block"},
            headers=get_auth_header(),
        )
        assert create_response.status_code == 200
        assert create_response.json()["action"] == "block"

        update_response = await client.post(
            f"/api/v1/domains/{domain.id}/decision",
            json={"action": "approve"},
            headers=get_auth_header(),
        )
        assert update_response.status_code == 200
        assert update_response.json()["action"] == "approve"
    finally:
        await _clear_domains(test_db)


@pytest.mark.asyncio
async def test_classify_domain_uses_service(client, test_db, monkeypatch):
    """Test the classification endpoint returns sanitized response."""
    domain = await _create_domain(test_db, "classification.test")

    class FakeClassificationService:
        async def classify_domain(self, domain_id, db):
            return SimpleNamespace(
                id=uuid4(),
                domain_id=domain_id,
                category="Tracker",
                confidence=90,
                reasoning="Reason",
                llm_provider="test",
                llm_model="test-model",
                created_at=datetime.now(timezone.utc),
            )

    monkeypatch.setattr(
        "app.services.classification.ClassificationService", FakeClassificationService
    )

    response = await client.post(
        f"/api/v1/domains/{domain.id}/classify",
        headers=get_auth_header(),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["classification"]["domain_id"] == str(domain.id)
