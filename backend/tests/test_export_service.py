"""Tests for export service."""

import uuid
from datetime import datetime

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.config import settings
from app.services.export_service import (
    ExportService,
    generate_csv_format,
    generate_hosts_format,
)


class TestGenerateHostsFormat:
    """Tests for generate_hosts_format function."""

    def test_generate_hosts_format_empty(self):
        """Test generating hosts format with empty list."""
        result = generate_hosts_format([])

        assert "# Donut-Hole Blocklist" in result
        assert "# Domains: 0" in result
        assert "0.0.0.0" not in result

    def test_generate_hosts_format_with_domains(self):
        """Test generating hosts format with domains."""
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"

        result = generate_hosts_format([mock_domain])

        assert "0.0.0.0 test.example.com" in result
        assert "# Domains: 1" in result


class TestGenerateCSVFormat:
    """Tests for generate_csv_format function."""

    def test_generate_csv_format_with_domain(self):
        """Test generating CSV format with domain."""
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"
        mock_domain.root_domain = "example.com"
        mock_domain.classification = None
        mock_domain.decision = None
        mock_domain.query_count = 0
        mock_domain.first_seen = None
        mock_domain.last_seen = None

        result = generate_csv_format([mock_domain])

        assert "domain,root_domain" in result
        assert "test.example.com,example.com" in result

    def test_generate_csv_format_with_classification(self):
        mock_domain = MagicMock()
        mock_domain.name = "phish.example.com"
        mock_domain.root_domain = "example.com"
        mock_domain.classification = MagicMock(category="malware", confidence=88)
        mock_domain.decision = MagicMock(action="block")
        mock_domain.query_count = 42
        mock_domain.first_seen = datetime(2024, 1, 1)
        mock_domain.last_seen = datetime(2024, 1, 2)

        result = generate_csv_format([mock_domain])

        assert "malware" in result
        assert "88" in result
        assert "block" in result
        assert "2024-01-01" in result
        assert "2024-01-02" in result


class TestExportService:
    """Tests for ExportService class."""

    @pytest.mark.asyncio
    async def test_generate_hosts_export(self):
        """Test generating hosts format export."""
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_domain]
        mock_db.execute.return_value = mock_result

        service = ExportService()
        result = await service.generate_hosts_export(mock_db)

        # Result is a list of strings
        assert isinstance(result, list)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_generate_csv_export(self):
        """Test generating CSV format export."""
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"
        mock_domain.root_domain = "example.com"
        mock_domain.classification = None
        mock_domain.decision = None
        mock_domain.query_count = 0
        mock_domain.first_seen = None
        mock_domain.last_seen = None

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_domain]
        mock_db.execute.return_value = mock_result

        service = ExportService()
        result = await service.generate_csv_export(mock_db)

        # Result is a list of dicts
        assert isinstance(result, list)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_generate_hosts_export_with_action_filter(self):
        """Test generating hosts export with action filter."""
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_domain]
        mock_db.execute.return_value = mock_result

        service = ExportService()
        result = await service.generate_hosts_export(mock_db, action="block")

        mock_db.execute.assert_called()

    @pytest.mark.asyncio
    async def test_generate_hosts_export_with_category(self):
        mock_domain = MagicMock()
        mock_domain.name = "test.example.com"

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_domain]
        mock_db.execute.return_value = mock_result

        service = ExportService()
        result = await service.generate_hosts_export(mock_db, category="malware")

        assert result == [mock_domain]
        mock_db.execute.assert_called_once()


class TestExportServiceFileWrites:
    """Tests for writing export files."""

    @pytest.mark.asyncio
    async def test_write_export_file_hosts(self, tmp_path, monkeypatch):
        export_dir = tmp_path / "exports"
        monkeypatch.setattr(settings, "export_path", str(export_dir))

        export_id = uuid.uuid4()
        mock_domain = MagicMock()
        mock_domain.name = "host.example.com"

        service = ExportService()
        result_path = await service.write_export_file([mock_domain], "hosts", export_id)

        assert result_path.exists()
        content = result_path.read_text()
        assert "0.0.0.0 host.example.com" in content

    @pytest.mark.asyncio
    async def test_write_export_file_csv(self, tmp_path, monkeypatch):
        export_dir = tmp_path / "exports"
        monkeypatch.setattr(settings, "export_path", str(export_dir))

        export_id = uuid.uuid4()
        mock_domain = MagicMock()
        mock_domain.name = "csv.example.com"
        mock_domain.root_domain = "example.com"
        mock_domain.classification = MagicMock(category="testing", confidence=55)
        mock_domain.decision = MagicMock(action="block")
        mock_domain.query_count = 3
        mock_domain.first_seen = datetime(2024, 5, 1)
        mock_domain.last_seen = datetime(2024, 5, 2)

        service = ExportService()
        result_path = await service.write_export_file([mock_domain], "csv", export_id)

        content = result_path.read_text()
        assert "csv.example.com" in content
        assert "testing" in content
        assert "55" in content

    @pytest.mark.asyncio
    async def test_write_export_file_invalid_format(self):
        service = ExportService()
        with pytest.raises(ValueError, match="Unsupported format"):
            await service.write_export_file([], "json", uuid.uuid4())
