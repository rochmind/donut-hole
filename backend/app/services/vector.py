"""Vector service for similarity search using pgvector.

This service queries stored semantic embeddings to find similar domains.
It does NOT generate embeddings - those are created during classification.
"""

import logging
import uuid
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.classification import Classification
from app.models.domain import Domain

logger = logging.getLogger(__name__)

# Similarity threshold (0-100 scale)
SIMILARITY_THRESHOLD = int(settings.vector_similarity_threshold * 100)


class VectorService:
    """Service for vector similarity search using pgvector.

    Uses stored semantic embeddings from classifications to find similar domains.
    All embeddings are generated during classification with semantic context
    (domain name + reasoning), enabling meaningful similarity matching.
    """

    def __init__(self):
        """Initialize vector service."""
        # Note: We don't need embedding_service here anymore
        # Embeddings are generated during classification, not during search
        pass

    async def find_similar_domains(
        self, domain: str, db: AsyncSession, limit: int = 5
    ) -> list[dict]:
        """Find similar domains using stored vector similarity.

        This method looks up the stored embedding_vector for the given domain
        and finds similar domains using cosine similarity. No new embeddings
        are generated during search.

        Args:
            domain: Domain name to find similar domains for
            db: Database session
            limit: Maximum number of similar domains to return

        Returns:
            List of similar domains with similarity scores, empty if:
            - Domain not found
            - Domain has no stored embedding_vector
            - No similar domains above threshold
        """
        # Look up the domain's stored embedding_vector
        domain_result = await db.execute(
            select(Domain, Classification)
            .join(Classification, Domain.id == Classification.domain_id, isouter=True)
            .where(Domain.name == domain)
        )
        row = domain_result.first()

        if not row:
            logger.debug(f"Domain not found: {domain}")
            return []

        domain_obj, classification = row

        if not classification or not classification.embedding_vector:
            logger.debug(
                "Domain has no stored embedding vector",
                extra={"domain": domain, "domain_id": str(domain_obj.id)},
            )
            return []

        # Search for similar domains using stored vector
        # Cosine similarity: 1 - (embedding_vector <=> query_vector)
        query = text("""
            SELECT 
                d.name as domain,
                c.category,
                c.confidence,
                1 - (c.embedding_vector <=> :query_vector::vector) as similarity
            FROM classifications c
            JOIN domains d ON c.domain_id = d.id
            WHERE c.embedding_vector IS NOT NULL
            AND d.name != :exclude_domain
            ORDER BY c.embedding_vector <=> :query_vector::vector
            LIMIT :limit
        """)

        try:
            # Convert list to PostgreSQL array literal format
            vector_str = "[" + ",".join(str(v) for v in classification.embedding_vector) + "]"

            result = await db.execute(
                query,
                {
                    "query_vector": vector_str,
                    "exclude_domain": domain,
                    "limit": limit,
                },
            )
            rows = result.fetchall()

            similar_domains = []
            for row in rows:
                similarity_pct = int(row.similarity * 100)
                if similarity_pct >= SIMILARITY_THRESHOLD:
                    similar_domains.append(
                        {
                            "domain": row.domain,
                            "category": row.category,
                            "confidence": row.confidence,
                            "score": similarity_pct,
                        }
                    )

            logger.debug(
                "Found similar domains",
                extra={
                    "domain": domain,
                    "similar_count": len(similar_domains),
                    "threshold": SIMILARITY_THRESHOLD,
                },
            )

            return similar_domains
        except Exception as e:
            logger.error(
                "Vector similarity search failed",
                extra={
                    "domain": domain,
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                },
            )
            return []

    async def find_similar_by_vector(
        self,
        embedding_vector: list[float],
        db: AsyncSession,
        limit: int = 5,
        exclude_domain: Optional[str] = None,
    ) -> list[dict]:
        """Find similar domains using a provided embedding vector.

        This is useful for finding similar domains when you already have
        an embedding vector, such as during classification.

        Args:
            embedding_vector: The embedding vector to search with
            db: Database session
            limit: Maximum number of similar domains to return
            exclude_domain: Optional domain name to exclude from results

        Returns:
            List of similar domains with similarity scores
        """
        query = text("""
            SELECT 
                d.name as domain,
                c.category,
                c.confidence,
                1 - (c.embedding_vector <=> :query_vector::vector) as similarity
            FROM classifications c
            JOIN domains d ON c.domain_id = d.id
            WHERE c.embedding_vector IS NOT NULL
            AND (:exclude_domain IS NULL OR d.name != :exclude_domain)
            ORDER BY c.embedding_vector <=> :query_vector::vector
            LIMIT :limit
        """)

        try:
            vector_str = "[" + ",".join(str(v) for v in embedding_vector) + "]"

            result = await db.execute(
                query,
                {
                    "query_vector": vector_str,
                    "exclude_domain": exclude_domain,
                    "limit": limit,
                },
            )
            rows = result.fetchall()

            similar_domains = []
            for row in rows:
                similarity_pct = int(row.similarity * 100)
                if similarity_pct >= SIMILARITY_THRESHOLD:
                    similar_domains.append(
                        {
                            "domain": row.domain,
                            "category": row.category,
                            "confidence": row.confidence,
                            "score": similarity_pct,
                        }
                    )

            return similar_domains
        except Exception as e:
            logger.error(
                "Vector similarity search failed",
                extra={
                    "exclude_domain": exclude_domain,
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                },
            )
            return []


# Global vector service
_vector_service: Optional[VectorService] = None


def get_vector_service() -> VectorService:
    """Get the global vector service."""
    global _vector_service
    if _vector_service is None:
        _vector_service = VectorService()
    return _vector_service
