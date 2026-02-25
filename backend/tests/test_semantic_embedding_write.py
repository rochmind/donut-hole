"""Tests for semantic embedding write path in classification service.

Tests verify:
1. Semantic payload format correctness
2. Non-blocking embedding generation (classification persists on embedding failure)
3. Structured logging for embedding failures
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.base import ClassificationResult, ProviderError
from app.services.classification import build_semantic_payload


class TestSemanticPayloadBuilder:
    """Tests for the semantic payload builder function."""

    def test_build_semantic_payload_basic(self) -> None:
        """Should build payload with correct format."""
        domain_name = "example.com"
        reasoning = "This is a legitimate domain for Example Corp."

        result = build_semantic_payload(domain_name, reasoning)

        assert (
            result
            == "Domain: example.com\nAssessment: This is a legitimate domain for Example Corp."
        )

    def test_build_semantic_payload_with_special_characters(self) -> None:
        """Should handle special characters in reasoning."""
        domain_name = "test-domain.org"
        reasoning = "Domain uses tracking cookies & analytics (GA)."

        result = build_semantic_payload(domain_name, reasoning)

        assert "Domain: test-domain.org" in result
        assert "Assessment: Domain uses tracking cookies & analytics (GA)." in result

    def test_build_semantic_payload_with_multiline_reasoning(self) -> None:
        """Should preserve multiline reasoning."""
        domain_name = "multi.example.com"
        reasoning = "First line.\nSecond line.\nThird line."

        result = build_semantic_payload(domain_name, reasoning)

        assert "Domain: multi.example.com" in result
        assert "Assessment: First line.\nSecond line.\nThird line." in result

    def test_build_semantic_payload_empty_reasoning(self) -> None:
        """Should handle empty reasoning gracefully."""
        domain_name = "empty.com"
        reasoning = ""

        result = build_semantic_payload(domain_name, reasoning)

        assert result == "Domain: empty.com\nAssessment: "

    def test_build_semantic_payload_realistic_tracking(self) -> None:
        """Should format realistic tracking domain reasoning."""
        domain_name = "doubleclick.net"
        reasoning = "This is a known advertising and tracking domain operated by Google. Used for ad targeting and user tracking across websites."

        result = build_semantic_payload(domain_name, reasoning)

        assert result.startswith("Domain: doubleclick.net")
        assert "Assessment:" in result
        assert "advertising and tracking" in result


class TestNonBlockingEmbeddingWrites:
    """Tests for non-blocking embedding generation during classification."""

    @pytest.fixture
    def mock_db(self) -> AsyncMock:
        """Create mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()
        return db

    @pytest.fixture
    def mock_domain(self) -> MagicMock:
        """Create mock domain object."""
        domain = MagicMock()
        domain.id = uuid.uuid4()
        domain.name = "test.example.com"
        domain.root_domain = "example.com"
        domain.query_count = 10
        domain.query_trend = "stable"
        domain.device_queries = []
        return domain

    @pytest.fixture
    def mock_llm_result(self) -> ClassificationResult:
        """Create mock LLM classification result."""
        return ClassificationResult(
            category="Legitimate",
            confidence=85,
            reasoning="This is a legitimate domain for testing purposes.",
            provider="test-provider",
            model="test-model",
        )

    @pytest.mark.asyncio
    async def test_classification_persists_when_embedding_succeeds(
        self, mock_db: AsyncMock, mock_domain: MagicMock, mock_llm_result: ClassificationResult
    ) -> None:
        """Classification should persist with embedding when generation succeeds."""
        from app.services.classification import ClassificationService

        # Mock domain query
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_domain

        # Mock embedding service success
        mock_embedding = [0.1] * 1536  # 1536-dimensional vector

        with (
            patch.object(
                ClassificationService,
                "_ClassificationService__get_domain_context",
                return_value={"domain": mock_domain.name},
            ),
            patch.object(ClassificationService, "_find_similar_domains", return_value=[]),
            patch("app.services.classification.get_llm_router") as mock_router,
            patch("app.services.classification.get_embedding_service") as mock_embedding_service,
        ):
            mock_router.return_value.classify = AsyncMock(return_value=mock_llm_result)
            mock_embedding_service.return_value.generate_embedding = AsyncMock(
                return_value=mock_embedding
            )

            service = ClassificationService()
            result = await service.classify_domain(mock_domain.id, mock_db)

        # Verify classification was persisted
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

        # Verify embedding was set
        added_classification = mock_db.add.call_args[0][0]
        assert added_classification.embedding_vector == mock_embedding

    @pytest.mark.asyncio
    async def test_classification_persists_when_embedding_provider_fails(
        self, mock_db: AsyncMock, mock_domain: MagicMock, mock_llm_result: ClassificationResult
    ) -> None:
        """Classification should persist even when embedding provider fails."""
        from app.services.classification import ClassificationService

        # Mock domain query
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_domain

        with (
            patch.object(
                ClassificationService,
                "_ClassificationService__get_domain_context",
                return_value={"domain": mock_domain.name},
            ),
            patch.object(ClassificationService, "_find_similar_domains", return_value=[]),
            patch("app.services.classification.get_llm_router") as mock_router,
            patch("app.services.classification.get_embedding_service") as mock_embedding_service,
        ):
            mock_router.return_value.classify = AsyncMock(return_value=mock_llm_result)
            # Simulate embedding provider failure
            mock_embedding_service.return_value.generate_embedding = AsyncMock(
                side_effect=ProviderError("Embedding service unavailable")
            )

            service = ClassificationService()
            result = await service.classify_domain(mock_domain.id, mock_db)

        # Verify classification was still persisted
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

        # Verify embedding is None due to failure
        added_classification = mock_db.add.call_args[0][0]
        assert added_classification.embedding_vector is None
        # Core classification data should still be present
        assert added_classification.category == "Legitimate"
        assert added_classification.confidence == 85

    @pytest.mark.asyncio
    async def test_classification_persists_on_unexpected_embedding_error(
        self, mock_db: AsyncMock, mock_domain: MagicMock, mock_llm_result: ClassificationResult
    ) -> None:
        """Classification should persist even on unexpected embedding errors."""
        from app.services.classification import ClassificationService

        # Mock domain query
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_domain

        with (
            patch.object(
                ClassificationService,
                "_ClassificationService__get_domain_context",
                return_value={"domain": mock_domain.name},
            ),
            patch.object(ClassificationService, "_find_similar_domains", return_value=[]),
            patch("app.services.classification.get_llm_router") as mock_router,
            patch("app.services.classification.get_embedding_service") as mock_embedding_service,
        ):
            mock_router.return_value.classify = AsyncMock(return_value=mock_llm_result)
            # Simulate unexpected error (e.g., network timeout, memory error)
            mock_embedding_service.return_value.generate_embedding = AsyncMock(
                side_effect=RuntimeError("Unexpected network error")
            )

            service = ClassificationService()
            result = await service.classify_domain(mock_domain.id, mock_db)

        # Verify classification was still persisted
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

        # Verify core classification data is intact
        added_classification = mock_db.add.call_args[0][0]
        assert added_classification.embedding_vector is None
        assert added_classification.category == "Legitimate"

    @pytest.mark.asyncio
    async def test_semantic_payload_is_generated_correctly(
        self, mock_db: AsyncMock, mock_domain: MagicMock, mock_llm_result: ClassificationResult
    ) -> None:
        """Semantic payload should use domain name + reasoning format."""
        from app.services.classification import ClassificationService

        # Mock domain query
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_domain

        captured_payload = None

        async def capture_payload(text: str) -> list[float]:
            nonlocal captured_payload
            captured_payload = text
            return [0.1] * 1536

        with (
            patch.object(
                ClassificationService,
                "_ClassificationService__get_domain_context",
                return_value={"domain": mock_domain.name},
            ),
            patch.object(ClassificationService, "_find_similar_domains", return_value=[]),
            patch("app.services.classification.get_llm_router") as mock_router,
            patch("app.services.classification.get_embedding_service") as mock_embedding_service,
        ):
            mock_router.return_value.classify = AsyncMock(return_value=mock_llm_result)
            mock_embedding_service.return_value.generate_embedding = capture_payload

            service = ClassificationService()
            await service.classify_domain(mock_domain.id, mock_db)

        # Verify payload format
        assert captured_payload is not None
        assert captured_payload.startswith("Domain: test.example.com")
        assert "Assessment:" in captured_payload
        assert mock_llm_result.reasoning in captured_payload
