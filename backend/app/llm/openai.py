"""OpenAI LLM provider."""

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


class OpenAIProvider(LLMProvider):
    """OpenAI provider implementation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize OpenAI provider."""
        self.api_key = api_key or settings.openai_api_key
        # Use provided model, or fall back to settings.llm_models["openai"], or default to gpt-4o-mini
        self.model = model or settings.llm_models.get("openai", "gpt-4o-mini")
        self.base_url = "https://api.openai.com/v1"
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)

    def is_available(self) -> bool:
        """Check if OpenAI is available."""
        return bool(self.api_key)

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using OpenAI."""
        if not self.is_available():
            raise ProviderError("OpenAI provider not available")

        prompt = CLASSIFICATION_PROMPT.format(categories=", ".join(CATEGORIES), domain=domain)

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_completion_tokens": 500,
                },
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()

            # Handle empty response
            response_text = response.text.strip()
            if not response_text:
                raise ProviderError("OpenAI returned empty response")

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Parse JSON from response with normalization
            parsed = self._normalize_parsed_result(self._parse_response(content))
            return ClassificationResult(
                category=parsed["category"],
                confidence=int(parsed["confidence"]),
                reasoning=parsed["reasoning"],
                provider="openai",
                model=self.model,
            )

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"OpenAI HTTP error: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise ProviderError(f"OpenAI classification failed: {e}")

    async def classify_batch(
        self, domains: list[str], context: Optional[dict] = None, timeout: int = 120
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call."""
        if not domains:
            return []

        if not self.is_available():
            raise ProviderError("OpenAI provider not available")

        # Build prompt with all domains
        domains_text = "\n".join([f"{i + 1}. {d}" for i, d in enumerate(domains)])
        prompt = CLASSIFICATION_BATCH_PROMPT.format(
            categories=", ".join(CATEGORIES), domains=domains_text
        )

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_completion_tokens": 4000,  # Increased for batch response
                },
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()

            response_text = response.text.strip()
            if not response_text:
                raise ProviderError("OpenAI returned empty response")

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Parse JSON array from response
            parsed_results = [
                self._normalize_parsed_result(r)
                for r in self._parse_batch_response(content, domains)
            ]

            return [
                ClassificationResult(
                    category=r["category"],
                    confidence=int(r["confidence"]),
                    reasoning=r["reasoning"],
                    provider="openai",
                    model=self.model,
                )
                for r in parsed_results
            ]

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"OpenAI HTTP error: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise ProviderError(f"OpenAI batch classification failed: {e}")

    def _parse_batch_response(self, content: str, expected_domains: list[str]) -> list[dict]:
        """Parse JSON array from batch LLM response."""
        # Try to extract JSON array
        # First try direct JSON parse
        try:
            data = json.loads(content)
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

        # Try to find array in content
        array_match = re.search(r"\[[\s\S]*\]", content)
        if array_match:
            try:
                data = json.loads(array_match.group())
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass

        # Fallback: try to parse each domain result individually
        results = []
        for domain in expected_domains:
            # Look for this domain in the content
            domain_match = re.search(
                rf'{{[^}}]*"domain"[^}}]*"{re.escape(domain)}"[^}}]*}}', content, re.IGNORECASE
            )
            if domain_match:
                try:
                    parsed = json.loads(domain_match.group())
                    results.append(parsed)
                    continue
                except json.JSONDecodeError:
                    pass

            # If we can't find it, create a placeholder
            results.append(
                {
                    "domain": domain,
                    "category": "Ambiguous",
                    "confidence": 0,
                    "reasoning": "Failed to parse classification",
                }
            )

        return results

    def _parse_response(self, content: str) -> dict:
        """Parse JSON from LLM response content."""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            raise ValueError(f"Failed to parse LLM response: {content[:100]}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using OpenAI."""
        if not self.is_available():
            raise ProviderError("OpenAI provider not available")

        try:
            response = await self.client.post(
                "/embeddings",
                json={
                    "model": settings.embedding_model,
                    "input": text,
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            response.raise_for_status()
            result = response.json()
            return result["data"][0]["embedding"]
        except Exception as e:
            raise ProviderError(f"OpenAI embedding failed: {e}")

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    def _normalize_category(self, raw_category: str) -> str:
        value = (raw_category or "").strip()
        if value in CATEGORIES:
            return value

        normalized = CATEGORY_ALIASES.get(value.lower())
        if normalized:
            return normalized

        return "Ambiguous"

    def _normalize_parsed_result(self, parsed: dict) -> dict:
        parsed["category"] = self._normalize_category(str(parsed.get("category", "")))
        return parsed
