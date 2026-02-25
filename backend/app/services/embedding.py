"""Embedding service for generating text embeddings."""
import logging
from typing import Optional

from app.llm.router import get_llm_router
from app.llm.base import ProviderError

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating text embeddings."""

    def __init__(self):
        """Initialize embedding service."""
        self.llm_router = get_llm_router()

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for text."""
        try:
            return await self.llm_router.generate_embedding(text)
        except ProviderError as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise

    async def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        embeddings = []
        for text in texts:
            try:
                embedding = await self.generate_embedding(text)
                embeddings.append(embedding)
            except ProviderError as e:
                logger.warning(f"Failed to generate embedding for {text}: {e}")
                embeddings.append([])
        return embeddings


# Global embedding service
_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """Get the global embedding service."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
