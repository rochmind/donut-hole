"""Pricing service for LLM cost tracking."""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# Fallback prices for providers not on OpenRouter
FALLBACK_PRICES: Dict[str, Dict[str, float]] = {
    # OpenCode Zen (fallback - prices may vary)
    "opencode/claude-3-5-haiku": {"input": 0.80, "output": 4.00},
    "opencode/big-pickle": {"input": 0.00, "output": 0.00},
    # Z.AI - Free
    "glm-4.7": {"input": 0.00, "output": 0.00},
    "glm-4.7-flash": {"input": 0.00, "output": 0.00},
    # LMStudio / Ollama - Local (free)
    "local": {"input": 0.00, "output": 0.00},
}


class PricingService:
    """Service for fetching and caching LLM pricing data."""

    _instance: Optional["PricingService"] = None
    _cache: Dict[str, Dict[str, float]] = {}
    _last_fetch: Optional[datetime] = None

    def __new__(cls) -> "PricingService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize the pricing service."""
        self.pricing_url = getattr(
            settings, "openrouter_pricing_url", "https://models.dev/api.json"
        )
        self.cache_hours = getattr(settings, "pricing_cache_hours", 24 * 7)  # 7 days

    def _is_cache_expired(self) -> bool:
        """Check if the cache has expired."""
        if self._last_fetch is None:
            return True
        return datetime.now() - self._last_fetch > timedelta(hours=self.cache_hours)

    async def fetch_prices(self) -> Dict[str, Dict[str, float]]:
        """Fetch prices from OpenRouter API."""
        logger.info(f"Fetching LLM prices from {self.pricing_url}")
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(self.pricing_url)
                response.raise_for_status()
                data = response.json()

            prices: Dict[str, Dict[str, float]] = {}
            for model in data.get("data", []):
                model_id = model.get("id", "")
                pricing = model.get("pricing", {})

                # Parse pricing (comes as strings like "0.0")
                try:
                    input_price = float(pricing.get("prompt", "0")) or 0.0
                    output_price = float(pricing.get("completion", "0")) or 0.0
                except (ValueError, TypeError):
                    input_price = 0.0
                    output_price = 0.0

                if model_id and (input_price > 0 or output_price > 0):
                    # Convert from price per token to price per million tokens
                    prices[model_id] = {
                        "input": input_price * 1_000_000,
                        "output": output_price * 1_000_000,
                    }

            self._cache = prices
            self._last_fetch = datetime.now()
            logger.info(f"Cached {len(prices)} model prices")
            return prices

        except Exception as e:
            logger.error(f"Failed to fetch prices: {e}")
            # Return cached data if available, otherwise return fallback
            if self._cache:
                return self._cache
            return FALLBACK_PRICES

    async def get_price(self, model: str) -> Dict[str, float]:
        """Get price for a specific model."""
        # Check cache expiration
        if self._is_cache_expired():
            await self.fetch_prices()

        # First check cache
        if model in self._cache:
            return self._cache[model]

        # Then check fallback prices
        if model in FALLBACK_PRICES:
            return FALLBACK_PRICES[model]

        # Check for partial matches (e.g., "gpt-4o-mini" might match "openai/gpt-4o-mini")
        for cached_model, price in self._cache.items():
            if cached_model.endswith(model) or model in cached_model:
                return price

        logger.warning(f"No price found for model: {model}, using $0.00")
        return {"input": 0.0, "output": 0.0}

    def calculate_cost(self, model: str, input_tokens: int, output_tokens: int) -> Dict[str, float]:
        """Calculate cost for given token counts."""
        # This is synchronous for performance - uses cached prices
        price = self._cache.get(model, FALLBACK_PRICES.get(model, {"input": 0.0, "output": 0.0}))

        input_cost = (input_tokens / 1_000_000) * price["input"]
        output_cost = (output_tokens / 1_000_000) * price["output"]

        return {
            "input_cost": round(input_cost, 6),
            "output_cost": round(output_cost, 6),
            "total_cost": round(input_cost + output_cost, 6),
        }


# Global instance
pricing_service: Optional[PricingService] = None


def get_pricing_service() -> PricingService:
    """Get the global pricing service instance."""
    global pricing_service
    if pricing_service is None:
        pricing_service = PricingService()
    return pricing_service
