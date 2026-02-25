"""Tests for authentication."""
import pytest
from fastapi import Depends, HTTPException
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.auth import create_access_token
from app.core.dependencies import get_current_user


@pytest.mark.asyncio
async def test_login_success():
    """Test successful login."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "change_me"}
        )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_username():
    """Test login with invalid username."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "wronguser", "password": "change_me"}
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_invalid_password():
    """Test login with invalid password."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "wrong_password"}
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_missing_credentials():
    """Test login with missing credentials."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "", "password": ""}
        )
    # Empty credentials are treated as invalid auth, not validation error
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_route_without_token():
    """Test accessing protected route without token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/domains")
    assert response.status_code == 401  # Not 403, returns 401 for missing auth


@pytest.mark.asyncio
async def test_protected_route_with_valid_token():
    """Test accessing protected route with valid token."""
    token = create_access_token(data={"sub": "admin"})
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains",
            headers={"Authorization": f"Bearer {token}"}
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_protected_route_with_invalid_token():
    """Test accessing protected route with invalid token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/domains",
            headers={"Authorization": "Bearer invalid-token"}
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_logout():
    """Test logout endpoint."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/v1/auth/logout")
    assert response.status_code == 200
    assert response.json()["message"] == "Logged out"
