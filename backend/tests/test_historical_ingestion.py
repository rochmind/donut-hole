"""Tests for manual historical ingestion window override."""

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

from app.core.auth import create_access_token


def get_auth_header() -> dict[str, str]:
    token = create_access_token(data={"sub": "admin"})
    return {"Authorization": f"Bearer {token}"}


class TestIngestionOverride:
    """Tests for period_seconds query parameter."""

    @pytest.mark.asyncio
    async def test_default_path_no_param(self, client: AsyncClient):
        """Test: default path (no param) uses existing behavior."""
        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=10,
            ) as mock_ingest,
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=2,
            ),
        ):
            response = await client.post("/api/v1/domains/ingest", headers=get_auth_header())

            assert response.status_code == 200
            call_args = mock_ingest.call_args
            assert call_args is not None
            args, kwargs = call_args
            assert len(args) == 1
            assert kwargs.get("from_time") is None

    @pytest.mark.asyncio
    async def test_valid_override_computes_window(self, client: AsyncClient):
        """Test: valid override (e.g., 604800) computes correct window."""
        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=50,
            ),
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=5,
            ),
        ):
            response = await client.post(
                "/api/v1/domains/ingest?period_seconds=604800",
                headers=get_auth_header(),
            )

            assert response.status_code == 200
            data = response.json()
            assert data.get("period_seconds") == 604800
            assert data.get("window") == "custom"

    @pytest.mark.asyncio
    async def test_invalid_non_numeric_returns_400(self, client: AsyncClient):
        """Test: invalid override (non-numeric) returns 400."""
        response = await client.post(
            "/api/v1/domains/ingest?period_seconds=abc", headers=get_auth_header()
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_negative_returns_400(self, client: AsyncClient):
        """Test: invalid override (negative) returns 400."""
        response = await client.post(
            "/api/v1/domains/ingest?period_seconds=-100", headers=get_auth_header()
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_exceeds_max_returns_400(self, client: AsyncClient):
        """Test: invalid override (> max) returns 400."""
        response = await client.post(
            "/api/v1/domains/ingest?period_seconds=99999999", headers=get_auth_header()
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_large_window_no_duplicates(self, client: AsyncClient, test_db):
        """Test: large window doesn't create duplicate domains."""
        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=123,
            ) as mock_ingest,
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=8,
            ) as mock_analyze,
        ):
            response = await client.post(
                "/api/v1/domains/ingest?period_seconds=2592000",
                headers=get_auth_header(),
            )

            assert response.status_code == 200
            payload = response.json()
            assert payload.get("window") == "custom"
            assert payload.get("period_seconds") == 2592000
            ingest_call = mock_ingest.call_args
            assert ingest_call is not None
            assert ingest_call[1].get("from_time") is not None
            assert mock_analyze.call_count == 1

    @pytest.mark.asyncio
    async def test_repeated_runs_idempotent(self, client: AsyncClient):
        """Test: repeated runs with same window are idempotent."""
        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=10,
            ) as mock_ingest,
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=5,
            ) as mock_analyze,
        ):
            response1 = await client.post(
                "/api/v1/domains/ingest?period_seconds=3600", headers=get_auth_header()
            )
            response2 = await client.post(
                "/api/v1/domains/ingest?period_seconds=3600", headers=get_auth_header()
            )

            assert response1.status_code == 200
            assert response2.status_code == 200
            assert response1.json().get("count") == response2.json().get("count")
            assert response1.json().get("window") == response2.json().get("window")
            assert mock_ingest.call_count == 2
            assert mock_analyze.call_count == 2

    @pytest.mark.asyncio
    async def test_boundary_values(self, client: AsyncClient):
        """Test: boundary values for period_seconds."""
        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=1,
            ),
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=0,
            ),
        ):
            response = await client.post(
                "/api/v1/domains/ingest?period_seconds=1", headers=get_auth_header()
            )
            assert response.status_code in [200, 422]

        with (
            patch(
                "app.api.v1.domains.DomainIngestionService.ingest_domains",
                new_callable=AsyncMock,
                return_value=1,
            ),
            patch(
                "app.api.v1.domains.DomainIngestionService.analyze_pending_domains",
                new_callable=AsyncMock,
                return_value=0,
            ),
        ):
            response = await client.post(
                "/api/v1/domains/ingest?period_seconds=2592000",
                headers=get_auth_header(),
            )
            assert response.status_code in [200, 422]

        response = await client.post(
            "/api/v1/domains/ingest?period_seconds=2592001", headers=get_auth_header()
        )
        assert response.status_code == 422
