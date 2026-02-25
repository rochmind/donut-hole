"""Unit tests for the classification service."""

import uuid

import pytest

from app.llm.base import AllProvidersFailedError, ClassificationResult
from app.services.classification import ClassificationService, calculate_combined_confidence


class StubDeviceQuery:
    def __init__(self, device_name: str, query_count: int) -> None:
        self.device_name = device_name
        self.query_count = query_count


class StubDomain:
    def __init__(self, domain_id: uuid.UUID) -> None:
        self.id = domain_id
        self.name = "malicious.dev"
        self.root_domain = "malicious.dev"
        self.query_count = 42
        self.query_trend = "spike"
        self.device_queries = [StubDeviceQuery("phone", 10), StubDeviceQuery("laptop", 5)]


class DummySession:
    def __init__(self, domain: StubDomain) -> None:
        self.domain = domain
        self.added = None
        self.committed = False
        self.refreshed_with = None

    class Result:
        def __init__(self, value: StubDomain) -> None:
            self._value = value

        def scalar_one_or_none(self) -> StubDomain:
            return self._value

    async def execute(self, query):  # pragma: no cover - only stubbed behavior
        return DummySession.Result(self.domain)

    def add(self, classification):
        self.added = classification

    async def commit(self):
        self.committed = True

    async def refresh(self, classification):
        self.refreshed_with = classification


class StubRouter:
    def __init__(self, embedding=None, embedding_exception: Exception | None = None) -> None:
        self.embedding = embedding
        self.embedding_exception = embedding_exception
        self.calls: list[tuple[str, dict]] = []

    async def classify(self, domain: str, context: dict) -> ClassificationResult:
        self.calls.append((domain, context))
        return ClassificationResult(
            category="malware",
            confidence=80,
            reasoning="deceptive domain",
            provider="stub",
            model="stub-llm",
        )

    async def generate_embedding(self, text: str) -> list[float] | None:
        if self.embedding_exception:
            raise self.embedding_exception
        return self.embedding


@pytest.fixture(autouse=True)
def reset_llm_router(monkeypatch):
    """Ensure each test configures a predictable router."""
    router = StubRouter(embedding=[0.1, 0.2])
    monkeypatch.setattr("app.services.classification.get_llm_router", lambda: router)
    monkeypatch.setattr("app.services.embedding.get_llm_router", lambda: router)
    monkeypatch.setattr("app.services.embedding._embedding_service", None)
    return router


def test_calculate_combined_confidence_weights_vector_when_threshold_met() -> None:
    assert calculate_combined_confidence(50) == 50
    assert calculate_combined_confidence(80, vector_match_score=90) == 86


@pytest.mark.asyncio
async def test_classify_domain_saves_classification(monkeypatch, reset_llm_router):
    service = ClassificationService()
    domain_id = uuid.uuid4()
    session = DummySession(StubDomain(domain_id))

    async def fake_find_similar(self, domain, db, limit=5):
        return [{"domain": "similar.dev", "score": 90}]

    monkeypatch.setattr(ClassificationService, "_find_similar_domains", fake_find_similar)

    classification = await service.classify_domain(domain_id, session)

    assert session.added is classification
    assert classification.domain_id == domain_id
    assert classification.category == "Malicious"
    assert classification.confidence == 86
    assert classification.embedding_vector == [0.1, 0.2]
    assert reset_llm_router.calls[0][1]["devices"][0]["name"] == "phone"


@pytest.mark.asyncio
async def test_classify_domain_propagates_llm_failure(monkeypatch):
    class FailingRouter(StubRouter):
        async def classify(self, domain: str, context: dict) -> ClassificationResult:
            raise AllProvidersFailedError("failed")

    monkeypatch.setattr("app.services.classification.get_llm_router", lambda: FailingRouter())
    service = ClassificationService()
    session = DummySession(StubDomain(uuid.uuid4()))

    with pytest.raises(AllProvidersFailedError):
        await service.classify_domain(session.domain.id, session)


@pytest.mark.asyncio
async def test_classify_domain_continues_when_embedding_fails(monkeypatch):
    router = StubRouter(embedding_exception=ValueError("fail"))
    monkeypatch.setattr("app.services.classification.get_llm_router", lambda: router)
    service = ClassificationService()
    session = DummySession(StubDomain(uuid.uuid4()))

    classification = await service.classify_domain(session.domain.id, session)

    assert classification.embedding is None
