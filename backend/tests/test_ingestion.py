"""Tests for domain ingestion service."""

import json
import pytest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import delete, select

from app.models.classification import Classification
from app.models.device_queries import DeviceQueries
from app.models.domain import Domain
import app.services.ingestion as ingestion_service
from app.services.ingestion import DomainIngestionService, extract_root_domain


def normalize_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class TestExtractRootDomain:
    """Tests for extract_root_domain function."""

    def test_extract_root_domain_basic(self):
        """Test basic domain extraction."""
        result = extract_root_domain("api.example.com")
        assert result == "example.com"

    def test_extract_root_domain_with_subdomain(self):
        """Test domain with multiple subdomains."""
        result = extract_root_domain("sub1.sub2.example.com")
        assert result == "example.com"

    def test_extract_root_domain_single_label(self):
        """Test single label domain."""
        result = extract_root_domain("localhost")
        # tldextract may return different results for single labels
        assert result in ["localhost", "localhost."]


class TestDomainIngestionService:
    """Tests for DomainIngestionService."""

    @pytest.fixture
    def mock_adapter(self):
        """Create a mock Pi-hole adapter."""
        adapter = MagicMock()
        adapter.get_all_domains = AsyncMock(return_value=[])
        adapter.get_devices = AsyncMock(return_value=[])
        adapter.close = AsyncMock()
        return adapter

    @pytest.mark.asyncio
    async def test_ingest_domains_empty(self, mock_adapter):
        """Test ingesting with no domains from Pi-hole."""
        service = DomainIngestionService(adapter=mock_adapter)
        mock_db = AsyncMock()

        result = await service.ingest_domains(mock_db)

        assert result == {"imported": 0}
        mock_adapter.get_all_domains.assert_awaited_once_with(from_time=None)

    @pytest.mark.asyncio
    async def test_ingest_domains_creates_new(self, mock_adapter):
        """Test ingesting creates new domains."""
        # Setup mock to return a domain
        mock_domain = MagicMock()
        mock_domain.domain = "test.example.com"
        mock_domain.first_seen = None
        mock_domain.last_seen = None
        mock_domain.query_count = 1

        mock_adapter.get_all_domains.return_value = [mock_domain]

        mock_db = AsyncMock()
        mock_db.add = MagicMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        service = DomainIngestionService(adapter=mock_adapter)
        result = await service.ingest_domains(mock_db)

        assert result == {"imported": 1}
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_ingest_domains_updates_existing(self, mock_adapter):
        """Test ingesting updates existing domains."""
        mock_domain = MagicMock()
        mock_domain.domain = "existing.example.com"
        mock_domain.first_seen = None
        mock_domain.last_seen = None
        mock_domain.query_count = 5

        mock_adapter.get_all_domains.return_value = [mock_domain]

        # Setup existing domain
        existing = MagicMock()
        existing.query_count = 10

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        mock_db.execute.return_value = mock_result

        service = DomainIngestionService(adapter=mock_adapter)
        result = await service.ingest_domains(mock_db)

        assert result == {"imported": 0}
        assert existing.last_seen == None
        assert existing.query_count == 15

    @pytest.mark.asyncio
    async def test_ingest_domains_deduplicates_across_piholes(self, monkeypatch, test_db):
        """Duplicate domains returned across multiple Pi-holes should merge instead of raising UniqueViolationError."""
        await test_db.execute(delete(Classification))
        await test_db.execute(delete(Domain))
        await test_db.commit()

        t1 = datetime(2026, 11, 28, 7, 31, 28, tzinfo=timezone.utc)
        t2 = datetime(2026, 11, 28, 8, 3, 38, tzinfo=timezone.utc)

        adp1 = MagicMock()
        adp1.base_url = "http://pihole-1:80"
        adp1.get_all_domains = AsyncMock(
            return_value=[
                SimpleNamespace(
                    domain="broker5-1.mel2.prod.zpath.net",
                    first_seen=t2,
                    last_seen=t2,
                    query_count=2,
                )
            ]
        )
        adp2 = MagicMock()
        adp2.base_url = "http://pihole-2:80"
        adp2.get_all_domains = AsyncMock(
            return_value=[
                SimpleNamespace(
                    domain="broker5-1.mel2.prod.zpath.net",
                    first_seen=t1,
                    last_seen=t1,
                    query_count=3,
                )
            ]
        )

        monkeypatch.setattr(ingestion_service, "refresh_daily_query_stats", AsyncMock())
        service = DomainIngestionService()
        monkeypatch.setattr(service, "_get_adapters", lambda: [adp1, adp2])

        result = await service.ingest_domains(test_db)
        assert result == {"imported": 1}

        row = (
            await test_db.execute(
                select(Domain).where(Domain.name == "broker5-1.mel2.prod.zpath.net")
            )
        ).scalar_one()
        assert row.query_count == 5
        assert normalize_timestamp(row.first_seen) == t1
        assert normalize_timestamp(row.last_seen) == t2

        # Re-ingest with naive datetimes (as returned by PiHoleAPIAdapter) against aware DB rows
        adp1.get_all_domains = AsyncMock(
            return_value=[
                SimpleNamespace(
                    domain="broker5-1.mel2.prod.zpath.net",
                    first_seen=datetime(2026, 11, 28, 8, 5, 0),
                    last_seen=datetime(2026, 11, 28, 8, 5, 0),
                    query_count=1,
                )
            ]
        )
        adp2.get_all_domains = AsyncMock(return_value=[])
        result2 = await service.ingest_domains(test_db)
        assert result2 == {"imported": 0}
        row2 = (
            await test_db.execute(
                select(Domain).where(Domain.name == "broker5-1.mel2.prod.zpath.net")
            )
        ).scalar_one()
        assert row2.query_count == 6
        assert normalize_timestamp(row2.last_seen) == datetime(2026, 11, 28, 8, 5, 0, tzinfo=timezone.utc)

    @pytest.mark.asyncio
    async def test_ingest_device_queries_empty(self, mock_adapter):
        """Test ingesting device queries with no devices."""
        mock_adapter.get_devices.return_value = []

        mock_db = AsyncMock()

        service = DomainIngestionService(adapter=mock_adapter)
        result = await service.ingest_device_queries(mock_db)

        assert result == 0
        mock_adapter.get_devices.assert_called_once()

    @pytest.mark.asyncio
    async def test_close(self, mock_adapter):
        """Test close method."""
        service = DomainIngestionService(adapter=mock_adapter)
        await service.close()

        mock_adapter.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_ingest_device_queries_creates_and_updates(self, mock_adapter, test_db):
        """Ensure device queries are created and then updated."""
        now = datetime.now(timezone.utc)
        domain = Domain(
            name="ads.example.com",
            root_domain="example.com",
            first_seen=now,
            last_seen=now,
            query_count=1,
            source="pihole-api",
        )
        test_db.add(domain)
        await test_db.commit()

        mock_adapter.get_devices.return_value = ["device-a"]
        device_info_one = SimpleNamespace(
            domain="ads.example.com",
            device_name="phone",
            query_count=2,
            first_seen=now,
            last_seen=now,
        )
        mock_adapter.get_device_domains = AsyncMock(return_value=[device_info_one])

        service = DomainIngestionService(adapter=mock_adapter)
        created = await service.ingest_device_queries(test_db)

        assert created == 1
        device_row = await test_db.execute(
            select(DeviceQueries).where(DeviceQueries.device_name == "phone")
        )
        stored = device_row.scalar_one()
        assert stored.query_count == 2
        assert normalize_timestamp(stored.last_seen) == now

        later = now + timedelta(hours=1)
        device_info_two = SimpleNamespace(
            domain="ads.example.com",
            device_name="phone",
            query_count=3,
            first_seen=now,
            last_seen=later,
        )
        mock_adapter.get_device_domains.return_value = [device_info_two]

        updated = await service.ingest_device_queries(test_db)
        assert updated == 0

        refreshed = await test_db.execute(
            select(DeviceQueries).where(DeviceQueries.device_name == "phone")
        )
        updated_row = refreshed.scalar_one()
        assert updated_row.query_count == 5
        assert normalize_timestamp(updated_row.last_seen) == later

    @pytest.mark.asyncio
    async def test_ingest_device_queries_skips_unknown_domain(self, mock_adapter, test_db):
        """Domains not present in the database should be skipped."""
        mock_adapter.get_devices.return_value = ["device-b"]
        unknown_domain = SimpleNamespace(
            domain="unknown.example",
            device_name="tablet",
            query_count=4,
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
        )
        mock_adapter.get_device_domains = AsyncMock(return_value=[unknown_domain])

        service = DomainIngestionService(adapter=mock_adapter)
        count = await service.ingest_device_queries(test_db)

        assert count == 0
        tablet_rows = await test_db.execute(
            select(DeviceQueries).where(DeviceQueries.device_name == "tablet")
        )
        assert tablet_rows.scalars().all() == []


class TestAnalyzePendingDomains:
    @pytest.mark.asyncio
    async def test_analyze_pending_domains_no_unclassified(self, test_db):
        """Returns zero when all domains are already classified."""
        await test_db.execute(delete(Classification))
        await test_db.execute(delete(Domain))
        await test_db.commit()
        now = datetime.now(timezone.utc)
        domain = Domain(
            name="safe.example",
            root_domain="example",
            first_seen=now,
            last_seen=now,
            query_count=1,
            source="pihole-api",
        )
        test_db.add(domain)
        await test_db.flush()
        classification = Classification(
            domain_id=domain.id,
            category="AD_TRACKING",
            confidence=80,
            reasoning="Already classified",
            llm_provider="test",
            llm_model="gpt-test",
        )
        test_db.add(classification)
        await test_db.commit()

        service = DomainIngestionService(adapter=AsyncMock())
        analyzed = await service.analyze_pending_domains(test_db)

        assert analyzed == 0

    @pytest.mark.asyncio
    async def test_analyze_pending_domains_batches(self, monkeypatch, test_db):
        """Classifications are created in batches and handle embedding failures."""
        await test_db.execute(delete(Classification))
        await test_db.execute(delete(Domain))
        await test_db.commit()
        base = datetime.now(timezone.utc)
        domains = [
            Domain(
                name="block.example",
                root_domain="example",
                first_seen=base,
                last_seen=base,
                query_count=1,
                source="pihole-api",
            ),
            Domain(
                name="malware.example",
                root_domain="example",
                first_seen=base,
                last_seen=base,
                query_count=1,
                source="pihole-api",
            ),
        ]
        test_db.add_all(domains)
        await test_db.commit()

        class MockClassificationResult:
            def __init__(self, category, confidence, reasoning, provider, model):
                self.category = category
                self.confidence = confidence
                self.reasoning = reasoning
                self.provider = provider
                self.model = model

        results = [
            MockClassificationResult("AD_TRACKING", 90, "Ads", "mock", "model-a"),
            MockClassificationResult("MALWARE", 75, "Malware", "mock", "model-b"),
        ]

        class FakeRouter:
            def __init__(self, payload):
                self.payload = payload
                self.embed_calls = 0

            async def classify_batch(self, domains, context=None, timeout=120):
                return self.payload

            async def generate_embedding(self, text):
                self.embed_calls += 1
                if self.embed_calls == 2:
                    raise RuntimeError("embedding failed")
                return [0.1, 0.2]

        fake_router = FakeRouter(results)
        monkeypatch.setattr("app.llm.router.LLMRouter", lambda: fake_router)
        monkeypatch.setattr("app.config.settings.llm_request_delay_seconds", 0.07)
        sleep_mock = AsyncMock()
        monkeypatch.setattr("asyncio.sleep", sleep_mock)

        service = DomainIngestionService(adapter=AsyncMock())
        analyzed = await service.analyze_pending_domains(test_db, batch_size=1)

        assert analyzed == 2
        sleep_mock.assert_awaited_once_with(0.07)

        classifications = (await test_db.execute(select(Classification))).scalars().all()
        assert len(classifications) == 2
        assert any(c.embedding is None for c in classifications)
        assert any(json.loads(c.embedding) == [0.1, 0.2] for c in classifications if c.embedding)
