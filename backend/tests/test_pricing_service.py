"""Unit tests for the pricing service."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.services.pricing import FALLBACK_PRICES, PricingService


@pytest.fixture(autouse=True)
def reset_pricing_service_state() -> None:
    PricingService._instance = None
    PricingService._cache = {}
    PricingService._last_fetch = None
    yield
    PricingService._instance = None
    PricingService._cache = {}
    PricingService._last_fetch = None


class DummyResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class DummyClient:
    def __init__(self, response: DummyResponse, **kwargs) -> None:
        self._response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def get(self, url: str):
        return self._response


class ExplodingClient(DummyClient):
    async def get(self, url: str):  # pragma: no cover - simulate network failure
        raise RuntimeError("boom")


@pytest.mark.asyncio
async def test_fetch_prices_parses_models(monkeypatch):
    payload = {
        "data": [
            {
                "id": "openai/gpt-4o",
                "pricing": {"prompt": "0.001", "completion": "0.002"},
            },
            {"id": "", "pricing": {"prompt": "0", "completion": "0"}},
        ]
    }
    response = DummyResponse(payload)

    monkeypatch.setattr(
        "app.services.pricing.httpx.AsyncClient",
        lambda **kwargs: DummyClient(response),
    )

    service = PricingService()
    prices = await service.fetch_prices()

    assert prices["openai/gpt-4o"]["input"] == 1000.0
    assert prices["openai/gpt-4o"]["output"] == 2000.0


@pytest.mark.asyncio
async def test_fetch_prices_returns_fallback_on_error(monkeypatch):
    monkeypatch.setattr(
        "app.services.pricing.httpx.AsyncClient",
        lambda **kwargs: ExplodingClient(DummyResponse({})),
    )

    service = PricingService()
    prices = await service.fetch_prices()

    assert prices == FALLBACK_PRICES


@pytest.mark.asyncio
async def test_get_price_prefers_cache_and_partial_match():
    service = PricingService()
    service._cache = {"openai/gpt-4o-mini": {"input": 500.0, "output": 1000.0}}
    service._last_fetch = datetime.now()

    price = await service.get_price("gpt-4o-mini")
    assert price == service._cache["openai/gpt-4o-mini"]

    partial = await service.get_price("gpt-4o")
    assert partial == service._cache["openai/gpt-4o-mini"]


@pytest.mark.asyncio
async def test_get_price_returns_fallback_when_missing(monkeypatch):
    service = PricingService()

    async def stub_fetch() -> dict:
        service._cache = {}
        service._last_fetch = datetime.now()
        return {}

    monkeypatch.setattr(service, "fetch_prices", stub_fetch)

    price = await service.get_price("glm-4.7")
    assert price == FALLBACK_PRICES["glm-4.7"]


def test_calculate_cost_uses_cached_prices():
    service = PricingService()
    service._cache = {"openai/gpt-4": {"input": 0.1, "output": 0.2}}

    costs = service.calculate_cost("openai/gpt-4", 500_000, 200_000)
    assert costs == {"input_cost": 0.05, "output_cost": 0.04, "total_cost": 0.09}

    fallback_costs = service.calculate_cost("unknown", 1_000_000, 1_000_000)
    assert fallback_costs == {"input_cost": 0.0, "output_cost": 0.0, "total_cost": 0.0}
