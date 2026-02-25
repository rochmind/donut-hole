"""OpenRouter LLM provider."""

import json
import re
from typing import Optional

import httpx

from app.config import settings
from app.llm.base import ClassificationResult, LLMProvider, ProviderError
from .constants import (
    CATEGORIES,
    CATEGORY_ALIASES,
    CLASSIFICATION_BATCH_PROMPT,
    CLASSIFICATION_PROMPT,
)

# OpenRouter uses different category names, so we need to map them
OPENROUTER_CATEGORIES = [
    "AD_TRACKING",
    "MALICIOUS",
    "PHISHING",
    "ADULT_CONTENT",
    "DECEPTIVE_DOWNLOADS",
    "CRYPTO_MINING",
    "DATA_COLLECTION",
    "SUSPICIOUS",
    "LEGITIMATE",
    "FALSE_POSITIVE",
]

OPENROUTER_TO_SHARED_MAP = {
    "AD_TRACKING": "Ads",
    "MALICIOUS": "Malicious",
    "PHISHING": "Phishing",
    "ADULT_CONTENT": "Porn",
    "DECEPTIVE_DOWNLOADS": "Malicious",
    "CRYPTO_MINING": "Malicious",
    "DATA_COLLECTION": "Trackers",
    "SUSPICIOUS": "Ambiguous",
    "LEGITIMATE": "Legitimate",
    "FALSE_POSITIVE": "Legitimate",
}


class OpenRouterProvider(LLMProvider):
    """OpenRouter provider implementation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize OpenRouter provider."""
        self.api_key = api_key or settings.openrouter_api_key
        self.model = model or settings.llm_models.get("openrouter", "free")
        self.base_url = "https://openrouter.ai/api/v1"
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)

    def is_available(self) -> bool:
        """Check if OpenRouter is available."""
        if not self.api_key:
            return False
        try:
            return True
        except Exception:
            return False

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using OpenRouter."""
        prompt = CLASSIFICATION_PROMPT.format(
            categories=", ".join(OPENROUTER_CATEGORIES), domain=domain
        )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://donut-hole.local",
            "X-Title": "Donut Hole",
        }

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 500,
                },
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Extract usage if available
            usage = result.get("usage", {})

            parsed = self._parse_response(content)
            return ClassificationResult(
                category=parsed["category"],
                confidence=int(parsed["confidence"]),
                reasoning=parsed["reasoning"],
                provider="openrouter",
                model=self.model,
            )

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"OpenRouter HTTP error: {e.response.status_code}")
        except Exception as e:
            raise ProviderError(f"OpenRouter classification failed: {e}")

    def _parse_response(self, content: str) -> dict:
        """Parse JSON from LLM response content."""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                # Map OpenRouter categories to shared categories
                if "category" in parsed:
                    openrouter_category = parsed["category"]
                    mapped_category = OPENROUTER_TO_SHARED_MAP.get(
                        openrouter_category,
                        CATEGORY_ALIASES.get(openrouter_category.lower(), "Ambiguous"),
                    )
                    parsed["category"] = mapped_category
                return parsed
            except json.JSONDecodeError:
                pass
        try:
            parsed = json.loads(content)
            # Map OpenRouter categories to shared categories
            if "category" in parsed:
                openrouter_category = parsed["category"]
                mapped_category = OPENROUTER_TO_SHARED_MAP.get(
                    openrouter_category,
                    CATEGORY_ALIASES.get(openrouter_category.lower(), "Ambiguous"),
                )
                parsed["category"] = mapped_category
            return parsed
        except json.JSONDecodeError:
            raise ValueError(f"Failed to parse LLM response: {content[:100]}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using OpenRouter."""
        raise ProviderError("Embedding not supported on OpenRouter")

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
