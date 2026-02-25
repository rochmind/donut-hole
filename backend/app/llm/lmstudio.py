"""LMStudio LLM provider (OpenAI-compatible local)."""

import json
import re
from typing import Optional

import httpx

from app.llm.base import ClassificationResult, LLMProvider, ProviderError
from app.llm.constants import (
    CATEGORY_ALIASES,
    CLASSIFICATION_BATCH_PROMPT,
    CLASSIFICATION_PROMPT,
    CATEGORIES,
)


class LMStudioProvider(LLMProvider):
    """LMStudio provider implementation (OpenAI-compatible local API)."""

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None):
        """Initialize LMStudio provider."""
        from app.config import settings

        self.base_url = base_url or f"{settings.lmstudio_base_url}/v1"
        self.model = model or settings.llm_models.get("lmstudio", "llama-3.1-8b")
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)

    def is_available(self) -> bool:
        """Check if LMStudio is available."""
        try:
            # Try a simple request to check availability
            import httpx
            import asyncio

            async def check():
                try:
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        response = await client.get(f"{self.base_url}/models")
                        return response.status_code == 200
                except Exception:
                    # If we can't connect, try a chat endpoint
                    try:
                        async with httpx.AsyncClient(timeout=5.0) as client:
                            response = await client.post(
                                f"{self.base_url}/chat/completions",
                                json={
                                    "model": self.model,
                                    "messages": [{"role": "user", "content": "hi"}],
                                    "max_tokens": 1,
                                },
                            )
                            return response.status_code in (200, 400)
                    except Exception:
                        return False

            return asyncio.run(check())
        except Exception:
            return False

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using LMStudio."""
        prompt = CLASSIFICATION_PROMPT.format(categories=", ".join(CATEGORIES), domain=domain)

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 500,
                },
                timeout=timeout,
            )
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            parsed = self._parse_response(content, [domain])
            if isinstance(parsed, list):
                parsed = (
                    parsed[0]
                    if parsed
                    else {"category": "Ambiguous", "confidence": 0, "reasoning": "No result"}
                )

            parsed_dict = (
                dict(parsed)
                if isinstance(parsed, dict)
                else {"category": "Ambiguous", "confidence": 0, "reasoning": "Parse error"}
            )

            normalized = self._normalize_parsed_result(parsed_dict)

            return ClassificationResult(
                category=normalized["category"],
                confidence=int(normalized["confidence"]),
                reasoning=normalized["reasoning"],
                provider="lmstudio",
                model=self.model,
            )

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"LMStudio HTTP error: {e.response.status_code}")
        except Exception as e:
            raise ProviderError(f"LMStudio classification failed: {e}")

    def _parse_response(
        self, content: str, expected_domains: Optional[list[str]] = None
    ) -> dict | list[dict]:
        """Parse JSON from LLM response content.

        Args:
            content: The raw response content from LLM
            expected_domains: Optional list of domain names to match results against

        Returns:
            Parsed JSON as dict or list of dicts
        """
        json_match = re.search(r"\{.*\}|\[.*\]", content, re.DOTALL)
        parsed = None

        if json_match:
            try:
                parsed = json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        if parsed is None:
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError:
                raise ValueError(f"Failed to parse LLM response: {content[:100]}")

        # If we got a list but have expected domains, try to match them
        if isinstance(parsed, list) and expected_domains:
            # Domain names might be normalized, try to match
            results = []
            for expected in expected_domains:
                expected_lower = expected.lower().replace("www.", "")
                found = False
                for item in parsed:
                    domain = item.get("domain", "").lower().replace("www.", "")
                    if expected_lower in domain or domain in expected_lower:
                        results.append(item)
                        found = True
                        break
                if not found:
                    # Use first result if no match
                    results.append(
                        parsed[0]
                        if parsed
                        else {"category": "OTHER", "confidence": 0, "reasoning": "No match"}
                    )
            return results

        return parsed

    def _normalize_category(self, raw_category: Optional[str]) -> str:
        """Normalize provider-specific category to shared constants."""
        value = (raw_category or "").strip()
        if value in CATEGORIES:
            return value

        normalized = CATEGORY_ALIASES.get(value.lower()) if value else None
        if normalized:
            return normalized

        return "Ambiguous"

    def _normalize_parsed_result(self, parsed: dict) -> dict:
        """Normalize the parsed result to ensure valid category/confidence values."""
        parsed_dict = dict(parsed) if isinstance(parsed, dict) else {}
        parsed_dict["category"] = self._normalize_category(parsed_dict.get("category"))

        confidence = parsed_dict.get("confidence", 0)
        try:
            parsed_dict["confidence"] = float(confidence)
        except (TypeError, ValueError):
            parsed_dict["confidence"] = 0

        reasoning = parsed_dict.get("reasoning")
        parsed_dict["reasoning"] = str(reasoning) if reasoning else ""

        return parsed_dict

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using LMStudio."""
        raise ProviderError("Embedding not supported on LMStudio")

    async def classify_batch(
        self, domains: list[str], context: Optional[dict] = None, timeout: int = 120
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call using LMStudio."""
        if not domains:
            return []

        domains_text = "\n".join([f"{i + 1}. {d}" for i, d in enumerate(domains)])
        prompt = CLASSIFICATION_BATCH_PROMPT.format(
            categories=", ".join(CATEGORIES), domains=domains_text
        )

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 1000,
                },
                timeout=timeout,
            )
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Parse response - may be array or single object
            parsed = self._parse_response(content, domains)

            if isinstance(parsed, list):
                results = parsed
            else:
                results = [parsed]

            classification_results = []
            for p in results:
                normalized = self._normalize_parsed_result(p)
                classification_results.append(
                    ClassificationResult(
                        category=normalized["category"],
                        confidence=int(normalized["confidence"]),
                        reasoning=normalized["reasoning"],
                        provider="lmstudio",
                        model=self.model,
                    )
                )

            # If we don't have enough results, fill with defaults
            while len(classification_results) < len(domains):
                classification_results.append(
                    ClassificationResult(
                        category="OTHER",
                        confidence=0,
                        reasoning="No classification returned",
                        provider="lmstudio",
                        model=self.model,
                    )
                )

            return classification_results

        except httpx.HTTPStatusError as e:
            raise ProviderError(f"LMStudio HTTP error: {e.response.status_code}")
        except Exception as e:
            raise ProviderError(f"LMStudio batch classification failed: {e}")

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
