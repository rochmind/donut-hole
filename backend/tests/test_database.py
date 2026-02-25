"""Tests for database module."""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from app.database import (
    get_db,
    AsyncSessionLocal,
    Base,
)


class TestDatabase:
    """Tests for database module."""

    def test_async_session_local(self):
        """Test AsyncSessionLocal exists."""
        assert AsyncSessionLocal is not None

    def test_base_exists(self):
        """Test Base exists."""
        assert Base is not None

    def test_get_db(self):
        """Test get_db generator."""
        # get_db is an async generator - just check it exists and is callable
        assert callable(get_db)

    def test_base_metadata(self):
        """Test Base metadata."""
        assert Base.metadata is not None
