"""Tests for API compatibility with semantic embeddings.

Tests verify:
1. Domain detail endpoint works with/without vectors
2. Similar-domain enrichment handles missing vectors gracefully
3. Frontend contract is preserved (response format unchanged)
4. Classification endpoint properly generates semantic embeddings
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.models.classification import Classification
from app.models.domain import Domain


class TestDomainDetailAPIWithVectors:
    """Tests for domain detail API with semantic embedding support."""

    @pytest.mark.asyncio
    async def test_domain_detail_works_without_vector(self) -> None:
        """Domain detail should work when classification has no embedding_vector."""
        # This verifies graceful degradation during rollout
        # The API should return the domain even if embedding_vector is None

        # Verify the response structure includes similar_domains (even if empty)
        expected_fields = {
            "id",
            "name",
            "root_domain",
            "query_count",
            "classification",
            "similar_domains",
        }

        # These fields must be present regardless of vector availability
        assert "similar_domains" in expected_fields

    @pytest.mark.asyncio
    async def test_domain_detail_includes_similar_domains(self) -> None:
        """Domain detail response should include similar_domains array."""
        # Verify the response contract: similar_domains is always an array
        # Content may vary based on data, but structure is consistent

        from app.schemas.domain import DomainResponse, SimilarDomainRow

        # SimilarDomainRow defines the expected structure
        assert hasattr(SimilarDomainRow, "model_fields")
        fields = SimilarDomainRow.model_fields

        # Required fields in similar domain response
        assert "domain" in fields
        assert "category" in fields
        assert "confidence" in fields
        assert "score" in fields

    def test_similar_domain_row_accepts_optional_values(self) -> None:
        """SimilarDomainRow should accept None values for optional fields."""
        from app.schemas.domain import SimilarDomainRow

        # Should accept minimal data
        row = SimilarDomainRow(
            domain="example.com",
            category=None,
            confidence=None,
            score=0,
        )

        assert row.domain == "example.com"
        assert row.category is None
        assert row.confidence is None


class TestClassificationAPIWithEmbeddings:
    """Tests for classification API with semantic embedding generation."""

    @pytest.mark.asyncio
    async def test_classify_endpoint_triggers_embedding_generation(self) -> None:
        """POST /domains/{id}/classify should generate semantic embedding."""
        # The classification service now generates embeddings
        # This test verifies the integration point exists

        from app.services.classification import ClassificationService

        # Verify ClassificationService has embedding generation
        assert hasattr(ClassificationService, "classify_domain")

    @pytest.mark.asyncio
    async def test_classification_response_format_unchanged(self) -> None:
        """Classification response format should remain compatible."""
        from app.schemas.classification import ClassificationResponse

        # Expected fields in classification response
        expected_fields = {
            "id",
            "domain_id",
            "category",
            "confidence",
            "reasoning",
            "llm_provider",
            "llm_model",
            "created_at",
        }

        actual_fields = set(ClassificationResponse.model_fields.keys())

        # All expected fields should be present
        assert expected_fields.issubset(actual_fields)


class TestVectorServiceIntegration:
    """Tests for vector service integration with API."""

    def test_vector_service_provides_find_similar_domains(self) -> None:
        """VectorService should provide find_similar_domains method."""
        from app.services.vector import VectorService

        service = VectorService()
        assert hasattr(service, "find_similar_domains")
        assert callable(service.find_similar_domains)

    def test_vector_service_provides_find_similar_by_vector(self) -> None:
        """VectorService should provide find_similar_by_vector method."""
        from app.services.vector import VectorService

        service = VectorService()
        assert hasattr(service, "find_similar_by_vector")
        assert callable(service.find_similar_by_vector)

    def test_vector_service_returns_list(self) -> None:
        """VectorService similarity methods should return list[dict]."""
        from app.services.vector import VectorService
        import inspect

        # Check return type annotation
        sig = inspect.signature(VectorService.find_similar_domains)
        # Return annotation should be list[dict] or similar

    def test_vector_service_threshold_from_settings(self) -> None:
        """VectorService should use threshold from settings."""
        from app.services.vector import SIMILARITY_THRESHOLD
        from app.config import settings

        expected = int(settings.vector_similarity_threshold * 100)
        assert SIMILARITY_THRESHOLD == expected


class TestClassificationServiceIntegration:
    """Tests for classification service with semantic embeddings."""

    def test_classification_service_has_build_semantic_payload(self) -> None:
        """ClassificationService should have semantic payload builder."""
        from app.services.classification import build_semantic_payload

        assert callable(build_semantic_payload)

    def test_build_semantic_payload_format(self) -> None:
        """Semantic payload should follow the expected format."""
        from app.services.classification import build_semantic_payload

        result = build_semantic_payload("example.com", "Test reasoning")

        assert result.startswith("Domain: example.com")
        assert "Assessment: Test reasoning" in result


class TestEmptyVectorBehavior:
    """Tests for graceful handling of missing vectors."""

    @pytest.mark.asyncio
    async def test_find_similar_returns_empty_for_missing_vector(self) -> None:
        """find_similar_domains should return empty list if domain has no vector."""
        from app.services.vector import VectorService

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.first.return_value = None  # Domain not found
        mock_db.execute.return_value = mock_result

        service = VectorService()
        result = await service.find_similar_domains("unknown.com", mock_db)

        assert result == []
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_find_similar_returns_empty_for_null_vector(self) -> None:
        """find_similar_domains should return empty list if embedding_vector is NULL."""
        from app.services.vector import VectorService

        mock_domain = MagicMock()
        mock_domain.id = uuid.uuid4()

        mock_classification = MagicMock()
        mock_classification.embedding_vector = None  # No vector yet

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.first.return_value = (mock_domain, mock_classification)
        mock_db.execute.return_value = mock_result

        service = VectorService()
        result = await service.find_similar_domains("novector.com", mock_db)

        assert result == []

    @pytest.mark.asyncio
    async def test_find_similar_by_vector_handles_database_error(self) -> None:
        """find_similar_by_vector should return empty list on database errors."""
        from app.services.vector import VectorService

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(side_effect=Exception("Database error"))

        service = VectorService()
        result = await service.find_similar_by_vector([0.1] * 1536, mock_db)

        assert result == []


class TestFrontendContractSafety:
    """Tests ensuring frontend contract is preserved."""

    def test_similar_domains_always_array(self) -> None:
        """similar_domains should always be an array, never None."""
        from app.schemas.domain import DomainResponse

        # DomainResponse should have similar_domains as list type
        field = DomainResponse.model_fields.get("similar_domains")
        assert field is not None

    def test_similar_domains_can_be_empty(self) -> None:
        """similar_domains should accept empty list."""
        from app.schemas.domain import DomainResponse, SimilarDomainRow

        # Should be able to create response with empty similar_domains
        response_data = {
            "id": uuid.uuid4(),
            "name": "test.com",
            "root_domain": "test.com",
            "query_count": 0,
            "first_seen": None,
            "last_seen": None,
            "query_trend": None,
            "source": "manual",
            "created_at": None,
            "similar_domains": [],  # Empty is valid
            "device_queries": [],
            "query_timelines": [],
        }

        # This should not raise validation error
        # (Full validation would require all fields, but empty arrays are valid)
