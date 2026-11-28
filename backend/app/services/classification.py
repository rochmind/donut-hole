"""Classification service for domain classification."""

import logging
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.llm.base import AllProvidersFailedError, ClassificationResult, ProviderError
from app.llm.router import get_llm_router
from app.models.classification import Classification
from app.models.domain import Domain
from app.services.embedding import get_embedding_service
from app.services.vector import get_vector_service

logger = logging.getLogger(__name__)

ALLOWED_CATEGORIES = {
    "Ads",
    "Trackers",
    "Porn",
    "Malicious",
    "Phishing",
    "Ambiguous",
    "Legitimate",
    "Local",
    "DNS-SD",
}

CATEGORY_ALIASES = {
    "add": "Ads",
    "ads": "Ads",
    "ad": "Ads",
    "advertising": "Ads",
    "ad_tracking": "Ads",
    "tracker": "Trackers",
    "trackers": "Trackers",
    "tracking": "Trackers",
    "porn": "Porn",
    "adult": "Porn",
    "adult_content": "Porn",
    "malicious": "Malicious",
    "malware": "Malicious",
    "phishing": "Phishing",
    "fishing": "Phishing",
    "ambiguous": "Ambiguous",
    "legitimate": "Legitimate",
    "benign": "Legitimate",
    "local": "Local",
    "internal": "Local",
    "arpa": "Local",
    "dns-sd": "DNS-SD",
    "dnssd": "DNS-SD",
    "srv": "DNS-SD",
}


def normalize_category(category: str) -> str:
    value = (category or "").strip()
    if value in ALLOWED_CATEGORIES:
        return value

    normalized = CATEGORY_ALIASES.get(value.lower())
    if normalized:
        return normalized

    return "Ambiguous"


def calculate_combined_confidence(
    llm_confidence: int, vector_match_score: Optional[int] = None
) -> int:
    """Calculate combined confidence from LLM and vector similarity."""
    if vector_match_score and vector_match_score >= int(settings.vector_similarity_threshold * 100):
        # Weight vector similarity higher when we have a good match
        return int((llm_confidence * 0.4) + (vector_match_score * 0.6))
    return llm_confidence


def build_semantic_payload(domain_name: str, reasoning: str) -> str:
    """Build semantic payload for embedding generation.

    Uses structured format:
        Domain: {domain_name}
        Assessment: {reasoning}

    This format provides semantic context beyond just the domain name,
    enabling better similarity matching based on domain purpose/behavior.

    Args:
        domain_name: The domain being classified
        reasoning: The LLM's classification reasoning

    Returns:
        Formatted semantic payload string
    """
    return f"Domain: {domain_name}\nAssessment: {reasoning}"


class ClassificationService:
    """Service for classifying domains using LLM."""

    def __init__(self):
        """Initialize classification service."""
        self.llm_router = get_llm_router()

    async def classify_domain(self, domain_id: uuid.UUID, db: AsyncSession) -> Classification:
        """Classify a domain and store the result."""
        from sqlalchemy.orm import selectinload

        # Get domain with eager loading of relationships
        result = await db.execute(
            select(Domain)
            .options(selectinload(Domain.device_queries))
            .where(Domain.id == domain_id)
        )
        domain = result.scalar_one_or_none()

        if not domain:
            raise ValueError(f"Domain {domain_id} not found")

        # Get context for classification
        context = await self._get_domain_context(domain, db)

        # Get classification from LLM
        try:
            llm_result = await self.llm_router.classify(domain.name, context)
        except AllProvidersFailedError as e:
            logger.error(f"All LLM providers failed for domain {domain.name}: {e}")
            raise

        # Check for similar domains for vector enhancement
        vector_match_domain = None
        vector_match_score = None

        try:
            similar = await self._find_similar_domains(domain.name, db)
            if similar:
                vector_match_domain = similar[0]["domain"]
                vector_match_score = similar[0]["score"]
        except Exception as e:
            logger.warning(f"Vector similarity search failed: {e}")

        # Calculate combined confidence
        confidence = calculate_combined_confidence(llm_result.confidence, vector_match_score)

        # Store classification
        classification = Classification(
            domain_id=domain_id,
            category=normalize_category(llm_result.category),
            confidence=confidence,
            reasoning=llm_result.reasoning,
            llm_provider=llm_result.provider,
            llm_model=llm_result.model,
        )

        # Generate semantic embedding (non-blocking)
        # Classification always commits even if embedding fails
        embedding_generated = False
        try:
            semantic_payload = build_semantic_payload(domain.name, llm_result.reasoning)
            embedding_service = get_embedding_service()
            embedding_vector = await embedding_service.generate_embedding(semantic_payload)
            classification.embedding_vector = embedding_vector
            embedding_generated = True
            logger.info(
                "Semantic embedding generated",
                extra={
                    "domain_id": str(domain_id),
                    "domain_name": domain.name,
                    "embedding_dimensions": len(embedding_vector),
                },
            )
        except ProviderError as e:
            logger.warning(
                "Embedding provider failed, classification will persist without vector",
                extra={
                    "domain_id": str(domain_id),
                    "domain_name": domain.name,
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                },
            )
        except Exception as e:
            logger.error(
                "Unexpected error during embedding generation, classification will persist without vector",
                extra={
                    "domain_id": str(domain_id),
                    "domain_name": domain.name,
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                },
            )

        db.add(classification)
        await db.commit()
        await db.refresh(classification)

        return classification

    async def _get_domain_context(self, domain: Domain, db: AsyncSession) -> dict:
        """Get context information for a domain."""
        context = {
            "domain": domain.name,
            "root_domain": domain.root_domain,
            "query_count": domain.query_count,
            "query_trend": domain.query_trend,
        }

        # Add device info if available
        if domain.device_queries:
            context["devices"] = [
                {
                    "name": dq.device_name,
                    "query_count": dq.query_count,
                }
                for dq in domain.device_queries[:5]
            ]

        return context

    async def _find_similar_domains(
        self, domain: str, db: AsyncSession, limit: int = 5
    ) -> list[dict]:
        """Find similar domains using stored vector similarity.

        Uses the vector service to find domains with similar semantic embeddings.
        Returns empty list if domain has no stored embedding.

        Args:
            domain: Domain name to find similar domains for
            db: Database session
            limit: Maximum number of similar domains to return

        Returns:
            List of similar domains with similarity scores
        """
        vector_service = get_vector_service()
        return await vector_service.find_similar_domains(domain, db, limit)
