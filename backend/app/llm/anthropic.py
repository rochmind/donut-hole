"""Anthropic LLM provider."""

import json
import re
from typing import Optional

import anthropic

from app.llm.base import ClassificationResult, LLMProvider, ProviderError
from .constants import (
    CATEGORIES,
    CATEGORY_ALIASES,
    CLASSIFICATION_BATCH_PROMPT,
    CLASSIFICATION_PROMPT,
)


class AnthropicProvider(LLMProvider):
    """Anthropic provider implementation."""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-3-sonnet-20240229"):
        """Initialize Anthropic provider."""
        self.api_key = api_key
        self.model = model
        self.client = None
        if self.api_key:
            self.client = anthropic.AsyncAnthropic(api_key=self.api_key)

    def is_available(self) -> bool:
        """Check if Anthropic is available."""
        return self.client is not None and bool(self.api_key)

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using Anthropic."""
        if not self.is_available():
            raise ProviderError("Anthropic provider not available")

        prompt = CLASSIFICATION_PROMPT.format(categories=", ".join(CATEGORIES), domain=domain)

        try:
            client = self.client
            assert client is not None
            response = await client.messages.create(
                model=self.model,
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                timeout=timeout,
            )

            content = self._extract_response_text(response)
            parsed = self._normalize_parsed_result(self._parse_response(content))
            return ClassificationResult(
                category=parsed["category"],
                confidence=int(parsed["confidence"]),
                reasoning=parsed["reasoning"],
                provider="anthropic",
                model=self.model,
            )
        except Exception as e:
            raise ProviderError(f"Anthropic classification failed: {e}")

    async def classify_batch(
        self, domains: list[str], context: Optional[dict] = None, timeout: int = 120
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call."""
        if not domains:
            return []

        if not self.is_available():
            raise ProviderError("Anthropic provider not available")

        domains_text = "\n".join([f"{i + 1}. {d}" for i, d in enumerate(domains)])
        prompt = CLASSIFICATION_BATCH_PROMPT.format(
            categories=", ".join(CATEGORIES), domains=domains_text
        )

        try:
            client = self.client
            assert client is not None
            response = await client.messages.create(
                model=self.model,
                max_tokens=4000,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                timeout=timeout,
            )

            content = self._extract_response_text(response)
            parsed_results = [
                self._normalize_parsed_result(r)
                for r in self._parse_batch_response(content, domains)
            ]

            return [
                ClassificationResult(
                    category=r["category"],
                    confidence=int(r["confidence"]),
                    reasoning=r["reasoning"],
                    provider="anthropic",
                    model=self.model,
                )
                for r in parsed_results
            ]
        except Exception as e:
            raise ProviderError(f"Anthropic batch classification failed: {e}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using Anthropic."""
        # Anthropic doesn't have an embedding API, raise error
        raise ProviderError("Anthropic does not support embeddings")

    def _extract_response_text(self, response) -> str:
        chunk = response.content[0]
        return getattr(chunk, "text", "") or getattr(chunk, "content", "") or str(chunk)

    def _parse_batch_response(self, content: str, expected_domains: list[str]) -> list[dict]:
        """Parse JSON array from batch LLM response.

        Results are aligned with expected_domains order. Missing domains
        are padded with default Ambiguous classifications.
        """
        parsed_list = None

        try:
            data = json.loads(content)
            if isinstance(data, list):
                parsed_list = data
        except json.JSONDecodeError:
            pass

        if parsed_list is None:
            array_match = re.search(r"\[[\s\S]*\]", content)
            if array_match:
                try:
                    data = json.loads(array_match.group())
                    if isinstance(data, list):
                        parsed_list = data
                except json.JSONDecodeError:
                    pass

        if parsed_list is not None:
            return self._align_results_to_domains(parsed_list, expected_domains)

        results = []
        for domain in expected_domains:
            domain_match = re.search(
                rf'{{[^}}]*"domain"[^}}]*"{re.escape(domain)}"[^}}]*}}',
                content,
                re.IGNORECASE,
            )
            if domain_match:
                try:
                    parsed = json.loads(domain_match.group())
                    results.append(parsed)
                    continue
                except json.JSONDecodeError:
                    pass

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

    def _align_results_to_domains(
        self, parsed_list: list[dict], expected_domains: list[str]
    ) -> list[dict]:
        """Align parsed results to expected domains order.

        Args:
            parsed_list: Results from LLM, may be unordered/incomplete
            expected_domains: Input domains in correct order

        Returns:
            Results aligned to expected_domains order with defaults for missing.
        """
        # Build lookup by domain (case-insensitive)
        domain_to_result: dict[str, dict] = {}
        for item in parsed_list:
            domain = item.get("domain", "")
            if domain:
                domain_to_result[domain.lower()] = item

        # Build results in expected order
        results = []
        for domain in expected_domains:
            matched = domain_to_result.get(domain.lower())
            if matched:
                # Ensure domain name matches exactly (case preserved)
                matched["domain"] = domain
                results.append(matched)
            else:
                # Pad with default for missing domain
                results.append(
                    {
                        "domain": domain,
                        "category": "Ambiguous",
                        "confidence": 0,
                        "reasoning": "Domain not found in LLM response",
                    }
                )

        return results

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
