"""LLM router with chain fallback and Gemini threat enrichment."""

import asyncio
import logging
import os
import uuid
from typing import Optional

import httpx

from app.config import settings
from app.llm.base import (
    AllProvidersFailedError,
    ClassificationResult,
    LLMProvider,
    ProviderError,
)
from app.llm.ollama import OllamaProvider
from app.llm.openai import OpenAIProvider
from app.llm.opencode_zen import OpenCodeZenProvider
from app.models.llm_usage import LLMUsage
from app.services.pricing import get_pricing_service

logger = logging.getLogger(__name__)

# Default fallback chain (priority order)
DEFAULT_CHAIN = ["openai", "opencode_zen", "ollama"]


async def _check_urlgemini_domain(domain: str) -> tuple[str, str]:
    """Query Gemini (gemini-flash-latest) for malicious domain threat intelligence."""
    api_key = getattr(settings, "gemini_api_key", "") or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return domain, "Lookup skipped (missing GEMINI_API_KEY)"

    def _run_check() -> str:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=(
                f"Assess the domain '{domain}' for DNS blocking. Reply in one short line "
                "starting with MALICIOUS (malware, phishing, C2, typosquatting), "
                "ADS (ad serving, ad networks, banners), "
                "TRACKERS (analytics, telemetry, user tracking), "
                "SUSPICIOUS, or LEGITIMATE (core web/app infrastructure, not ads/trackers), "
                "followed by a brief reason."
            ),
        )

        return (response.text or "").strip() or "LEGITIMATE (no threats detected)"

    try:
        result = await asyncio.to_thread(_run_check)
        return domain, result
    except Exception as exc:
        return domain, f"Lookup unavailable ({exc})"

async def enrich_context_with_urlgemini(
    domains: list[str], context: Optional[dict]
) -> dict:
    """Attach live URLgemini threat intelligence to the LLM context dict."""
    enriched = dict(context) if context else {}
    semaphore = asyncio.Semaphore(5)

    async def _bounded_check(d: str) -> tuple[str, str]:
        async with semaphore:
            return await _check_urlgemini_domain(d)

    results = await asyncio.gather(*(_bounded_check(d) for d in domains))
    enriched["urlgemini_threat_intel"] = dict(results)
    return enriched

async def _check_urlgemini_domains_batch(domains: list[str]) -> dict[str, str]:
    """Query Gemini (gemini-3.5-flash-lite) in a single batched call for domain threat intel."""
    if not domains:
        return {}

    api_key = getattr(settings, "gemini_api_key", "") or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return {d: "Lookup skipped (missing GEMINI_API_KEY)" for d in domains}

    def _run_batch_check() -> dict[str, str]:
        import json
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        domain_list = "\n".join(f"- {d}" for d in domains)
        prompt = (
            "Assess each domain below for DNS blocking. Return a JSON object mapping each exact "
            "domain string to a one-line assessment starting with one of these exact prefixes: "
            "MALICIOUS (malware, phishing, C2, typosquatting), "
            "ADS (ad serving, ad networks, banners), "
            "TRACKERS (analytics, telemetry, user tracking), "
            "SUSPICIOUS, or "
            "LEGITIMATE (core web/app infrastructure, not ads/trackers), "
            "followed by a colon and a brief reason.\n\n"
            f"Domains:\n{domain_list}"
        )

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        raw = (response.text or "").strip()
        parsed = json.loads(raw) if raw else {}
        return {
            d: str(parsed.get(d, "LEGITIMATE: No threats detected")).strip()
            for d in domains
        }

    try:
        return await asyncio.to_thread(_run_batch_check)
    except Exception as exc:
        logger.warning(f"Gemini batch threat lookup failed: {exc}")
        return {d: f"Lookup unavailable ({exc})" for d in domains}


async def _check_urlgemini_domain(domain: str) -> tuple[str, str]:
    """Single-domain helper wrapping the batched Gemini threat check."""
    res = await _check_urlgemini_domains_batch([domain])
    return domain, res.get(domain, "Lookup unavailable")


async def enrich_context_with_urlgemini(
    domains: list[str], context: Optional[dict]
) -> dict:
    """Attach live URLgemini threat intelligence to the LLM context dict in one API call."""
    enriched = dict(context) if context else {}
    unique_domains = list(dict.fromkeys(domains))
    enriched["urlgemini_threat_intel"] = await _check_urlgemini_domains_batch(
        unique_domains
    )
    return enriched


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
        enriched_context = await enrich_context_with_urlgemini([domain], context)

        for provider_name in self.chain:
            provider = self.providers.get(provider_name)
            if not provider or not provider.is_available():
                logger.info(
                    f"Provider {provider_name} not available, trying next"
                )
                continue

            try:
                logger.info(f"Attempting classification with {provider_name}")
                result = await provider.classify(
                    domain, enriched_context, timeout
                )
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

        raise AllProvidersFailedError(
            f"All providers failed: {'; '.join(errors)}"
        )

    async def classify_batch(
        self,
        domains: list[str],
        context: Optional[dict] = None,
        timeout: int = 600,
        domain_ids: Optional[list[str]] = None,
    ) -> list[ClassificationResult]:
        """Classify multiple domains in a single LLM call using the provider chain.

        Tries batch classification with each provider in chain until one
        succeeds.
        """
        errors = []
        enriched_context = await enrich_context_with_urlgemini(domains, context)

        for provider_name in self.chain:
            provider = self.providers.get(provider_name)
            if not provider or not provider.is_available():
                logger.info(
                    f"Provider {provider_name} not available for batch, trying"
                    " next"
                )
                continue

            try:
                logger.info(
                    f"Attempting batch classification with {provider_name}"
                    f" ({len(domains)} domains)"
                )
                results = await provider.classify_batch(
                    domains, enriched_context, timeout
                )
                logger.info(
                    f"Successfully batch classified with {provider_name}"
                )

                # Track usage for each result
                batch_size = len(domains)

                for i, result in enumerate(results):
                    domain_id = (
                        domain_ids[i]
                        if domain_ids and i < len(domain_ids)
                        else None
                    )
                    try:
                        await self._track_usage(
                            result, domain_id, domain_count=batch_size
                        )
                    except Exception as e:
                        logger.warning(f"Failed to track usage: {e}")

                return results
            except ProviderError as e:
                logger.warning(f"Provider {provider_name} batch failed: {e}")
                errors.append(f"{provider_name}: {e}")
                continue

        raise AllProvidersFailedError(
            f"All providers failed for batch: {'; '.join(errors)}"
        )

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

_router_instance: Optional[LLMRouter] = None

def get_llm_router() -> LLMRouter:
    """Return the singleton LLMRouter instance configured from settings."""
    global _router_instance
    if _router_instance is None:
        chain = getattr(settings, "llm_provider_chain", None)
        if isinstance(chain, str):
            chain = [c.strip() for c in chain.split(",") if c.strip()]
        _router_instance = LLMRouter(chain=chain)
    return _router_instance


def reset_llm_router() -> None:
    """Reset the cached LLMRouter instance when settings change."""
    global _router_instance
    _router_instance = None
