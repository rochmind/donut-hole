"""Tests for export API."""
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.auth import create_access_token


def get_auth_header():
    token = create_access_token(data={"sub": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_get_exports_unauthorized():
    """Test getting exports without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/export")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_exports_success():
    """Test getting export history with authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/export",
            headers=get_auth_header()
        )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_create_export_unauthorized():
    """Test creating export without authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"format": "hosts", "action": "block"}
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_export_success():
    """Test creating export with authentication."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"format": "hosts", "action": "block"},
            headers=get_auth_header()
        )
    assert response.status_code in [200, 201, 202]


@pytest.mark.asyncio
async def test_create_export_invalid_format():
    """Test creating export with invalid format."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"format": "invalid_format", "action": "block"},
            headers=get_auth_header()
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_export_missing_format():
    """Test creating export without format field."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"action": "block"},
            headers=get_auth_header()
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_export_invalid_action():
    """Test creating export with invalid action filter."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"format": "hosts", "action": "invalid_action"},
            headers=get_auth_header()
        )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_export_with_category_filter():
    """Test creating export with category filter."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export",
            json={"format": "hosts", "action": "block", "category": "MALICIOUS"},
            headers=get_auth_header()
        )
    assert response.status_code in [200, 201, 202]


@pytest.mark.asyncio
async def test_get_scheduled_exports():
    """Test getting scheduled exports."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/export/scheduled",
            headers=get_auth_header()
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_create_scheduled_export():
    """Test creating scheduled export."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export/scheduled",
            json={
                "name": "Daily Blocklist",
                "format": "hosts",
                "action": "block",
                "schedule_cron": "0 3 * * *",
                "is_active": True
            },
            headers=get_auth_header()
        )
    assert response.status_code in [200, 201]


@pytest.mark.asyncio
async def test_create_scheduled_export_invalid_cron():
    """Test creating scheduled export with invalid cron."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/export/scheduled",
            json={
                "name": "Invalid Cron",
                "format": "hosts",
                "action": "block",
                "schedule_cron": "invalid",
                "is_active": True
            },
            headers=get_auth_header()
        )
    assert response.status_code == 422
