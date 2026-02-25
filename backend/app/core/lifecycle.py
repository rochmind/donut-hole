"""Service lifecycle management for dependency injection.

This module provides context managers for creating and cleaning up services
outside of FastAPI request contexts (e.g., scheduler jobs, CLI scripts).
"""

import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

from app.config import settings
from app.llm.router import DEFAULT_CHAIN, LLMRouter
from app.services.classification import ClassificationService
from app.services.embedding import EmbeddingService
from app.services.vector import VectorService

logger = logging.getLogger(__name__)


@dataclass
class ServiceContainer:
    """Container holding all application services."""

    llm_router: LLMRouter
    embedding_service: EmbeddingService
    vector_service: VectorService
    classification_service: ClassificationService


@asynccontextmanager
async def managed_services() -> AsyncIterator[ServiceContainer]:
    """Context manager that creates and cleans up all services.

    Use this for code that runs outside FastAPI request context:
        - Scheduler jobs
        - CLI scripts
        - Background tasks

    Example:
        async with managed_services() as services:
            result = await services.classification_service.classify_domain(
                domain_id, db
            )

    Yields:
        ServiceContainer with all services initialized
    """
    # Initialize services
    chain = settings.llm_provider_chain if settings.llm_provider_chain else DEFAULT_CHAIN
    llm_router = LLMRouter(chain=chain)

    embedding_service = EmbeddingService(llm_router)
    vector_service = VectorService()
    classification_service = ClassificationService(llm_router, embedding_service, vector_service)

    container = ServiceContainer(
        llm_router=llm_router,
        embedding_service=embedding_service,
        vector_service=vector_service,
        classification_service=classification_service,
    )

    try:
        yield container
    finally:
        # Clean up resources
        try:
            await llm_router.close()
            logger.debug("Services cleaned up successfully")
        except Exception as e:
            logger.warning(f"Error during service cleanup: {e}")


async def create_classification_service() -> ClassificationService:
    """Create a ClassificationService without lifecycle management.

    WARNING: The caller is responsible for calling llm_router.close()
    when done. Prefer managed_services() when possible.

    Returns:
        ClassificationService instance (caller must manage lifecycle)
    """
    chain = settings.llm_provider_chain if settings.llm_provider_chain else DEFAULT_CHAIN
    llm_router = LLMRouter(chain=chain)
    embedding_service = EmbeddingService(llm_router)
    vector_service = VectorService()

    return ClassificationService(llm_router, embedding_service, vector_service)
