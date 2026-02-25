"""Tests for scheduler service."""

import uuid

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.config import settings
from app.services.scheduler import SchedulerService


class TestSchedulerService:
    """Tests for SchedulerService class."""

    @pytest.fixture
    def scheduler_service(self):
        """Create a scheduler service instance."""
        return SchedulerService()

    @pytest.mark.asyncio
    async def test_ingest_domains_job(self, scheduler_service):
        """Test domain ingestion job."""
        with patch.object(
            scheduler_service.ingestion_service, "ingest_domains", new_callable=AsyncMock
        ) as mock_ingest:
            mock_ingest.return_value = 5

            await scheduler_service.ingest_domains_job()

            mock_ingest.assert_called_once()

    @pytest.mark.asyncio
    async def test_ingest_device_queries_job(self, scheduler_service):
        """Test device queries ingestion job."""
        with patch.object(
            scheduler_service.ingestion_service, "ingest_device_queries", new_callable=AsyncMock
        ) as mock_ingest:
            mock_ingest.return_value = 10

            await scheduler_service.ingest_device_queries_job()

            mock_ingest.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_scheduled_export_job_not_found(self, scheduler_service):
        """Test scheduled export job when export not found."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with patch("app.services.scheduler.AsyncSessionLocal") as mock_session:
            mock_session.return_value.__aenter__.return_value = mock_db

            await scheduler_service.run_scheduled_export_job("test-uuid")

            mock_db.execute.assert_called()

    @pytest.mark.asyncio
    async def test_run_scheduled_export_job_inactive(self, scheduler_service):
        """Test scheduled export job when export is inactive."""
        mock_scheduled = MagicMock()
        mock_scheduled.is_active = False

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_scheduled
        mock_db.execute.return_value = mock_result

        with patch("app.services.scheduler.AsyncSessionLocal") as mock_session:
            mock_session.return_value.__aenter__.return_value = mock_db

            await scheduler_service.run_scheduled_export_job("test-uuid")

            # Should not generate export if inactive

    def test_scheduler_initialization(self):
        """Test scheduler initializes correctly."""
        service = SchedulerService()

        assert service.scheduler is not None
        assert service.ingestion_service is not None


def test_scheduler_start_and_shutdown(monkeypatch):
    fake_scheduler = MagicMock()
    monkeypatch.setattr(
        settings,
        "pihole_poll_interval",
        600,
    )
    monkeypatch.setattr(
        "app.services.scheduler.AsyncIOScheduler",
        MagicMock(return_value=fake_scheduler),
    )

    service = SchedulerService()

    service.start()

    assert fake_scheduler.add_job.call_count == 2
    fake_scheduler.add_job.assert_any_call(
        service.ingest_domains_job,
        "interval",
        minutes=10,
        id="domain_ingestion",
        name="Domain Ingestion",
    )
    fake_scheduler.add_job.assert_any_call(
        service.ingest_device_queries_job,
        "interval",
        minutes=10,
        id="device_queries_ingestion",
        name="Device Queries Ingestion",
    )
    fake_scheduler.start.assert_called_once()

    service.shutdown()

    fake_scheduler.shutdown.assert_called_once()


@pytest.mark.asyncio
async def test_run_scheduled_export_job_success(monkeypatch, tmp_path):
    mock_db = AsyncMock()
    mock_result = MagicMock()
    scheduled = MagicMock()
    scheduled.is_active = True
    scheduled.format = "hosts"
    mock_result.scalar_one_or_none.return_value = scheduled
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__.return_value = mock_db
    session_context.__aexit__ = AsyncMock()
    monkeypatch.setattr(
        "app.services.scheduler.AsyncSessionLocal", MagicMock(return_value=session_context)
    )

    domains = [MagicMock() for _ in range(3)]
    fake_export_service = MagicMock()
    fake_export_service.generate_hosts_export = AsyncMock(return_value=domains)
    fake_export_service.write_export_file = AsyncMock(return_value=tmp_path / "export.hosts")
    monkeypatch.setattr("app.services.scheduler.get_export_service", lambda: fake_export_service)

    service = SchedulerService()
    export_id = uuid.uuid4()

    await service.run_scheduled_export_job(export_id)

    fake_export_service.generate_hosts_export.assert_awaited_once()
    fake_export_service.write_export_file.assert_awaited_once_with(
        domains, scheduled.format, export_id
    )
    mock_db.commit.assert_awaited_once()
    assert scheduled.last_domain_count == len(domains)
