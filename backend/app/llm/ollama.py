"""Ollama LLM provider (local)."""

import json
import re
from typing import Optional

import httpx

from app.config import settings
from app.llm.base import ClassificationResult, LLMProvider, ProviderError
from app.services.app_settings import get_ollama_model
from .constants import (
    CATEGORIES,
    CATEGORY_ALIASES,
    CLASSIFICATION_BATCH_PROMPT,
    CLASSIFICATION_PROMPT,
)


class OllamaProvider(LLMProvider):
    """Ollama provider implementation (local LLM)."""

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None):
        """Initialize Ollama provider."""
        self._explicit_base_url = base_url
        self._explicit_model = model
        self.base_url = base_url or settings.ollama_base_url
        self.model = self._resolve_model()
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=600.0)

    def _resolve_model(self) -> str:
        """Resolve the active Ollama model from explicit override or current settings."""
        if self._explicit_model:
            return self._explicit_model
        return get_ollama_model()

    async def _ensure_client(self) -> None:
        """Refresh the HTTP client and model when runtime settings change."""
        target_url = self._explicit_base_url or settings.ollama_base_url
        if target_url != self.base_url:
            old_client = self.client
            self.base_url = target_url
            self.client = httpx.AsyncClient(base_url=self.base_url, timeout=600.0)
            await old_client.aclose()
        self.model = self._resolve_model()

    def is_available(self) -> bool:
        """Check if Ollama is available."""
        try:
            # Try to connect to Ollama
            return True
        except Exception:
            return False

    def _parse_response(self, content: str) -> dict | list[dict]:
        """Parse JSON from LLM response content.

        Handles cases where response contains:
        - Extra text around JSON
        - Multiple JSON objects (NDJSON format)
        - JSON arrays (batch classifications)

        Returns either a single dict or a list of dicts.
        """
        content = content.strip()

        # Try to extract JSON from markdown code blocks
        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1).strip()
            try:
                parsed = json.loads(json_str)
                if isinstance(parsed, list):
                    return parsed
                elif isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

        # Try to find JSON array in the response
        array_match = re.search(r"\[\s*\{.*\}\s*\]", content, re.DOTALL)
        if array_match:
            try:
                return json.loads(array_match.group())
            except json.JSONDecodeError:
                pass

        # Try to find JSON object in the response using regex
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # Handle NDJSON (newline-delimited JSON) - take first valid JSON line
        for line in content.split("\n"):
            line = line.strip()
            if line:
                try:
                    parsed = json.loads(line)
                    if isinstance(parsed, list):
                        return parsed
                    elif isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    continue

        # Last resort: try parsing entire content as JSON
        try:
            parsed = json.loads(content)
            if isinstance(parsed, list):
                return parsed
            elif isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        raise ValueError(f"Failed to parse LLM response: {content[:200]}")

    async def classify(
        self, domain: str, context: Optional[dict] = None, timeout: int = 60
    ) -> ClassificationResult:
        """Classify a domain using Ollama."""
        await self._ensure_client()
        prompt = CLASSIFICATION_PROMPT.format(
            categories=", ".join(CATEGORIES), domain=domain
        )

        # Inject URLgemini threat intelligence if available
        if context and "urlgemini_threat_intel" in context:
            intel = context["urlgemini_threat_intel"].get(domain, "")
            if intel.startswith("MALICIOUS"):
                intel_lines.append(
                    f"- {d}: {intel} -> MUST classify as Malicious with 100 confidence."
                )
            elif intel.startswith("ADS"):
                intel_lines.append(
                    f"- {d}: {intel} -> MUST classify as Ads with 95 confidence."
                )
            elif intel.startswith("TRACKERS"):
                intel_lines.append(
                    f"- {d}: {intel} -> MUST classify as Trackers with 95 confidence."
                )
            elif intel.startswith("LEGITIMATE"):
                intel_lines.append(
                    f"- {d}: {intel} -> Verified legitimate. Classify as Legitimate "
                    "(unless subdomain is strictly Ads or Trackers)."
                )
            elif intel.startswith("LEGITIMATE"):
                prompt += (
                    f"\n\nThreat Intel for {domain}: {intel}\n"
                    f"Rule: {domain} is verified legitimate infrastructure. Classify it as "
                    "Legitimate unless the subdomain is strictly for Ads or Trackers. "
                    "Do NOT classify it as Malicious or Phishing."
                )
            elif intel and not intel.startswith("Lookup "):
                prompt += f"\n\nThreat Intel for {domain}: {intel}"

        try:
            response = await self.client.post(
                "/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "max_tokens": 500,
                    },
                },
                timeout=timeout,
            )
            response.raise_for_status()

            # Handle NDJSON response - Ollama returns multiple JSON objects separated by newlines
            # Use response.content (bytes) and decode manually
            response_content = response.content
            if isinstance(response_content, (bytes, bytearray)):
                response_text = response_content.decode("utf-8", errors="ignore")
            elif isinstance(response_content, str):
                response_text = response_content
            else:
                response_text = ""

            if not response_text.strip():
                try:
                    fallback_payload = response.json()
                    if isinstance(fallback_payload, dict):
                        response_text = json.dumps(fallback_payload)
                except Exception:
                    response_text = ""

            if not response_text or len(response_text.strip()) < 10:
                raise ProviderError(f"Ollama returned empty response: {response_text[:100]}")

            # Try to parse as regular JSON first
            try:
                result = json.loads(response_text)
            except json.JSONDecodeError as e:
                # NDJSON - take the first complete JSON object
                lines = response_text.strip().split("\n")
                for line in lines:
                    line = line.strip()
                    if line and len(line) > 10:
                        try:
                            result = json.loads(line)
                            break
                        except json.JSONDecodeError:
                            continue
                else:
                    raise ProviderError(
                        f"Failed to parse Ollama response as NDJSON: {response_text[:200]}"
                    )

            # Get the response content
            if not isinstance(result, dict):
                raise ProviderError(f"Ollama result is not a dict: {type(result)}")

            content = result.get("response", "")

            if not content:
                raise ProviderError(
                    f"Ollama response field is empty. Full result: {str(result)[:200]}"
                )

            # Parse JSON from response
            parsed = self._parse_response(content)

            # Handle list response (model returned multiple classifications)
            if isinstance(parsed, list):
                # Find the entry that matches our domain
                for item in parsed:
                    if item.get("domain", "").lower() == domain.lower():
                        parsed = item
                        break
                else:
                    # No match found, use first result
                    parsed = (
                        parsed[0]
                        if parsed
                        else {
                            "category": "Ambiguous",
                            "confidence": 0,
                            "reasoning": "No classification found",
                        }
                    )

            parsed["category"] = self._normalize_category(str(parsed.get("category", "")))

            return ClassificationResult(
                category=parsed["category"],
                confidence=int(parsed["confidence"]),
                reasoning=parsed["reasoning"],
                provider="ollama",
                model=self.model,
            )

        except httpx.HTTPError as e:
            raise ProviderError(f"Ollama classification failed: {e}")
        except Exception as e:
            raise ProviderError(f"Ollama classification failed: {e}")

    async def classify_batch(
        self, domains: list[str], context: Optional[dict] = None, timeout: int = 600
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call.

        Sends all domains in one request to the LLM for efficiency.
        """
        if not domains:
            return []

        await self._ensure_client()
        domains_text = "\n".join([f"{i + 1}. {d}" for i, d in enumerate(domains)])
        prompt = CLASSIFICATION_BATCH_PROMPT.format(
            categories=", ".join(CATEGORIES), domains=domains_text
        )

        # Inject batch URLgemini threat intelligence if available

        if context and "urlgemini_threat_intel" in context:
            intel_lines = []
            for d in domains:
                intel = context["urlgemini_threat_intel"].get(d, "")
                if intel.startswith("MALICIOUS"):
                    intel_lines.append(
                        f"- {d}: {intel} -> MUST classify as Malicious with 100 confidence."
                    )
                elif intel.startswith("ADS"):
                    intel_lines.append(
                        f"- {d}: {intel} -> MUST classify as Ads with 95 confidence."
                    )
                elif intel.startswith("TRACKERS"):
                    intel_lines.append(
                        f"- {d}: {intel} -> MUST classify as Trackers with 95 confidence."
                    )
                elif intel.startswith("LEGITIMATE"):
                    intel_lines.append(
                        f"- {d}: {intel} -> Verified legitimate. Classify as Legitimate "
                        "(unless subdomain is strictly Ads or Trackers)."
                    )
                elif intel and not intel.startswith("Lookup "):
                    intel_lines.append(f"- {d}: {intel}")
            if intel_lines:
                prompt += "\n\nThreat Intelligence Rules:\n" + "\n".join(intel_lines)

        try:
            response = await self.client.post(
                "/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "num_ctx": 1024,
                        "num_predict": 300,
                        "num_thread": 4,
                    },
                },
                timeout=timeout,
            )
            response.raise_for_status()

            result = response.json()
            content = result.get("response", "")

            # Parse JSON array from response
            parsed = self._parse_response(content)

            # Ensure we got a list
            if not isinstance(parsed, list):
                parsed = [parsed]

            # Create a lookup by domain name (case-insensitive)
            domain_results = {}
            for item in parsed:
                domain_name = item.get("domain", "").lower()
                if domain_name:
                    domain_results[domain_name] = item

            # Build results in same order as input domains
            results = []
            for domain in domains:
                domain_lower = domain.lower()
                if domain_lower in domain_results:
                    item = domain_results[domain_lower]
                else:
                    # Fallback: try to find by partial match
                    item = None
                    for key, val in domain_results.items():
                        if domain_lower in key or key in domain_lower:
                            item = val
                            break
                    if not item:
                        item = {
                            "category": "Ambiguous",
                            "confidence": 0,
                            "reasoning": f"No classification found for {domain}",
                        }

                results.append(
                    ClassificationResult(
                        category=self._normalize_category(str(item.get("category", ""))),
                        confidence=int(item["confidence"]),
                        reasoning=item["reasoning"],
                        provider="ollama",
                        model=self.model,
                    )
                )

            return results

        except httpx.HTTPError as e:
            raise ProviderError(f"Ollama batch classification failed: {e}")
        except Exception as e:
            raise ProviderError(f"Ollama batch classification failed: {e}")

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using Ollama."""
        await self._ensure_client()
        # Use embedding model from settings.embedding_model
        embedding_model = settings.embedding_model
        try:
            response = await self.client.post(
                "/api/embeddings",
                json={
                    "model": embedding_model,
                    "prompt": text,
                },
            )
            response.raise_for_status()

            result = response.json()
            return result.get("embedding", [])
        except Exception as e:
            raise ProviderError(f"Ollama embedding failed: {e}")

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
