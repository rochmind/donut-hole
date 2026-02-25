"""Z.AI LLM provider (GLM)."""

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

# Z.AI uses the same category names as OpenRouter, so we need to map them
ZAI_CATEGORIES = [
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

ZAI_TO_SHARED_MAP = {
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


class ZaiProvider(LLMProvider):
    """Z.AI (GLM) provider implementation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize Z.AI provider."""
        self.api_key = api_key or settings.zai_api_key
        self.model = model or settings.llm_models.get("zai", "glm-4.7-flash")
        self.base_url = "https://api.z.ai/api/coding/paas/v4"
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)

    def is_available(self) -> bool:
        """Check if Z.AI is available."""
        if not self.api_key:
            return False
        try:
            return True
        except Exception:
            return False

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using Z.AI."""
        prompt = CLASSIFICATION_PROMPT.format(categories=", ".join(ZAI_CATEGORIES), domain=domain)

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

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

            parsed = self._parse_response(content)
            return ClassificationResult(
                category=parsed["category"],
                confidence=int(parsed["confidence"]),
                reasoning=parsed["reasoning"],
                provider="zai",
                model=self.model,
            )

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"Z.AI HTTP error: {e.response.status_code}")
        except Exception as e:
            raise ProviderError(f"Z.AI classification failed: {e}")

    def _parse_response(self, content: str) -> dict:
        """Parse JSON from LLM response content."""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                # Map Z.AI categories to shared categories
                if "category" in parsed:
                    zai_category = parsed["category"]
                    mapped_category = ZAI_TO_SHARED_MAP.get(
                        zai_category, CATEGORY_ALIASES.get(zai_category.lower(), "Ambiguous")
                    )
                    parsed["category"] = mapped_category
                return parsed
            except json.JSONDecodeError:
                pass
        try:
            parsed = json.loads(content)
            # Map Z.AI categories to shared categories
            if "category" in parsed:
                zai_category = parsed["category"]
                mapped_category = ZAI_TO_SHARED_MAP.get(
                    zai_category, CATEGORY_ALIASES.get(zai_category.lower(), "Ambiguous")
                )
                parsed["category"] = mapped_category
            return parsed
        except json.JSONDecodeError:
            raise ValueError(f"Failed to parse LLM response: {content[:100]}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using Z.AI."""
        raise ProviderError("Embedding not supported on Z.AI")

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
