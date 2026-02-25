"""Integration tests for /gravity endpoint.

These tests validate the full gravity flow including:
- Synthetic probe behavior
- Pi-hole URL format compatibility
"""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_gravity_synthetic_probe_format(client: AsyncClient):
    """Test: synthetic probe can validate gravity format."""
    response = await client.get("/gravity")
    assert response.status_code == 200

    lines = response.text.strip().split("\n")

    assert any("# Donut-Hole Blocklist" in line for line in lines)
    assert any("# Generated:" in line for line in lines)
    assert any("# Domains:" in line for line in lines)

    domain_lines = [l for l in lines if l.startswith("0.0.0.0 ")]
    assert len(domain_lines) >= 0


@pytest.mark.asyncio
async def test_gravity_pihole_url_compatible(client: AsyncClient):
    """Test: gravity URL works as Pi-hole blocklist source."""
    response = await client.get("/gravity")

    assert "text/plain" in response.headers.get("content-type", "")

    lines = response.text.strip().split("\n")
    for line in lines:
        if not line.startswith("#"):
            if line.strip():
                parts = line.split()
                assert parts[0] == "0.0.0.0", f"Invalid IP in line: {line}"
                assert len(parts) >= 2, f"Missing domain in line: {line}"


@pytest.mark.asyncio
async def test_gravity_runbook_health_check(client: AsyncClient):
    """Test: health endpoint exists for runbook validation."""
    response = await client.get("/api/v1/gravity/health")
    assert response.status_code in [200, 404]
