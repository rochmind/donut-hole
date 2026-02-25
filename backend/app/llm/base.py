"""Base LLM provider interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ClassificationResult:
    """Result from LLM classification."""

    category: str
    confidence: int
    reasoning: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMProvider(ABC):
    """Base class for LLM providers."""

    @abstractmethod
    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using the LLM."""
        pass

    async def classify_batch(
        self, domains: list[str], context: Optional[dict] = None, timeout: int = 120
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call.

        Default implementation: call classify for each domain.
        Providers should override this for efficient batch processing.

        Args:
            domains: List of domain names to classify
            context: Optional context for classification
            timeout: Request timeout in seconds

        Returns:
            List of ClassificationResult for each domain (in same order)
        """
        # Default implementation: call classify for each domain
        results = []
        for domain in domains:
            result = await self.classify(domain, context, timeout)
            results.append(result)
        return results

    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for text."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the provider is available and configured."""
        pass


class ProviderError(Exception):
    """Error when LLM provider fails."""

    pass


class AllProvidersFailedError(Exception):
    """Error when all LLM providers fail."""

    pass
