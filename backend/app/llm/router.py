"""LLM router with chain fallback."""

import logging
import uuid
from typing import Optional

from app.config import settings
from app.llm.base import AllProvidersFailedError, ClassificationResult, LLMProvider, ProviderError
from app.llm.openai import OpenAIProvider
from app.llm.opencode_zen import OpenCodeZenProvider
from app.llm.ollama import OllamaProvider
from app.models.llm_usage import LLMUsage
from app.services.pricing import get_pricing_service

logger = logging.getLogger(__name__)

# Default fallback chain (priority order)
DEFAULT_CHAIN = ["openai", "opencode_zen", "ollama"]


class LLMRouter:
    """Router for LLM providers with chain fallback."""

    def __init__(self, chain: Optional[list[str]] = None):
        """Initialize the router."""
        self.chain = chain or DEFAULT_CHAIN
        self.providers = {
            "opencode_zen": OpenCodeZenProvider(),
            "ollama": OllamaProvider(),
            "openai": OpenAIProvider(),
        }

    async def classify(
        self,
        domain: str,
        context: Optional[dict] = None,
        timeout: int = 60,
        domain_id: Optional[str] = None,
    ) -> ClassificationResult:
        """Classify a domain using the provider chain."""
        errors = []

        for provider_name in self.chain:
            provider = self.providers.get(provider_name)
            if not provider or not provider.is_available():
                logger.info(f"Provider {provider_name} not available, trying next")
                continue

            try:
                logger.info(f"Attempting classification with {provider_name}")
                result = await provider.classify(domain, context, timeout)
                logger.info(f"Successfully classified with {provider_name}")

                # Track usage asynchronously (don't block the response)
                try:
                    await self._track_usage(result, domain_id, domain_count=1)
                except Exception as e:
                    logger.warning(f"Failed to track usage: {e}")

                return result
            except ProviderError as e:
                logger.warning(f"Provider {provider_name} failed: {e}")
                errors.append(f"{provider_name}: {e}")
                continue

        raise AllProvidersFailedError(f"All providers failed: {'; '.join(errors)}")

    async def classify_batch(
        self,
        domains: list[str],
        context: Optional[dict] = None,
        timeout: int = 600,
        domain_ids: Optional[list[str]] = None,
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call using the provider chain.

        Tries batch classification with each provider in chain until one succeeds.
        """
        errors = []

        for provider_name in self.chain:
            provider = self.providers.get(provider_name)
            if not provider or not provider.is_available():
                logger.info(f"Provider {provider_name} not available for batch, trying next")
                continue

            try:
                logger.info(
                    f"Attempting batch classification with {provider_name} ({len(domains)} domains)"
                )
                results = await provider.classify_batch(domains, context, timeout)
                logger.info(f"Successfully batch classified with {provider_name}")

                # Track usage for each result
                batch_size = len(domains)

                for i, result in enumerate(results):
                    domain_id = domain_ids[i] if domain_ids and i < len(domain_ids) else None
                    try:
                        await self._track_usage(result, domain_id, domain_count=batch_size)
                    except Exception as e:
                        logger.warning(f"Failed to track usage: {e}")

                return results
            except ProviderError as e:
                logger.warning(f"Provider {provider_name} batch failed: {e}")
                errors.append(f"{provider_name}: {e}")
                continue

        raise AllProvidersFailedError(f"All providers failed for batch: {'; '.join(errors)}")

    async def _track_usage(
        self,
        result: ClassificationResult,
        domain_id: Optional[str] = None,
        domain_count: int = 1,
    ):
        """Track LLM usage and cost."""
        try:
            pricing_service = get_pricing_service()
            cost = pricing_service.calculate_cost(
                result.model, result.input_tokens, result.output_tokens
            )

            usage = LLMUsage(
                provider=result.provider,
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                total_tokens=result.input_tokens + result.output_tokens,
                input_cost=cost["input_cost"],
                output_cost=cost["output_cost"],
                total_cost=cost["total_cost"],
                domain_id=uuid.UUID(domain_id) if domain_id else None,
                domain_count=domain_count,
            )

            # Save to database
            from app.database import AsyncSessionLocal

            async with AsyncSessionLocal() as db:
                db.add(usage)
                await db.commit()

            logger.info(
                f"Usage tracked: {result.provider}/{result.model} - "
                f"{usage.total_tokens} tokens, ${usage.total_cost}"
            )
        except Exception as e:
            logger.warning(f"Failed to track usage: {e}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using the configured provider."""
        # Use the configured embedding provider from settings
        embedding_provider = settings.embedding_provider
        
        provider = self.providers.get(embedding_provider)
        if provider and provider.is_available():
            try:
                return await provider.generate_embedding(text)
            except ProviderError:
                pass

        # Fallback: try other providers if configured one fails
        for provider_name, provider in self.providers.items():
            if provider_name != embedding_provider and provider.is_available():
                try:
                    return await provider.generate_embedding(text)
                except ProviderError:
                    continue

        raise ProviderError("No embedding provider available")

    def get_available_providers(self) -> list[str]:
        """Get list of available providers."""
        return [name for name, provider in self.providers.items() if provider.is_available()]


# Global router instance
router: Optional[LLMRouter] = None


def get_llm_router() -> LLMRouter:
    """Get the global LLM router instance."""
    global router
    if router is None:
        # Use the chain from settings if available, otherwise use default
        chain = settings.llm_provider_chain if settings.llm_provider_chain else DEFAULT_CHAIN
        router = LLMRouter(chain=chain)
    return router


def reset_llm_router() -> None:
    """Reset cached LLM router and embedding service so updated settings take effect."""
    global router
    router = None
    try:
        from app.services import embedding as embedding_module

        embedding_module._embedding_service = None
    except Exception:
        pass
