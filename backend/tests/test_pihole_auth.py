"""
Unit tests for Pi-hole adapter authentication.
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock

from app.adapters.pihole import (
    PiHoleAPIAdapter,
    PiHoleSession,
    PiHoleAuthError,
    PiHoleConnectionError,
    PiHoleRateLimitError,
)
import httpx


class TestPiHoleSession:
    """Tests for PiHoleSession dataclass."""
    
    def test_session_is_expired_returns_true_when_old(self):
        """GIVEN a session older than validity + buffer
        WHEN is_expired() is called
        THEN returns True
        """
        session = PiHoleSession(
            sid="test-sid",
            csrf="test-csrf",
            validity=300,
            created_at=datetime.utcnow() - timedelta(seconds=350)
        )
        
        assert session.is_expired() is True
    
    def test_session_is_expired_returns_false_when_fresh(self):
        """GIVEN a fresh session
        WHEN is_expired() is called
        THEN returns False
        """
        session = PiHoleSession(
            sid="test-sid",
            csrf="test-csrf",
            validity=300,
            created_at=datetime.utcnow()
        )
        
        assert session.is_expired() is False


class TestPiHoleAuthentication:
    """Tests for Pi-hole authentication."""
    
    @pytest.mark.asyncio
    async def test_authenticate_success(self):
        """GIVEN a valid password
        WHEN _authenticate is called
        THEN returns session with sid and csrf
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://localhost:8088",
            password="test_password"
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json = MagicMock(return_value={
            "session": {
                "sid": "test-sid-123",
                "csrf": "test-csrf-456",
                "validity": 300
            }
        })
        
        adapter._client = MagicMock()
        adapter._client.post = AsyncMock(return_value=mock_response)
        
        session = await adapter._authenticate()
        
        assert session.sid == "test-sid-123"
        assert session.csrf == "test-csrf-456"
        assert session.validity == 300
    
    @pytest.mark.asyncio
    async def test_authenticate_invalid_password(self):
        """GIVEN an invalid password
        WHEN _authenticate is called
        THEN raises PiHoleAuthError
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://localhost:8088",
            password="wrong_password"
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json = MagicMock(return_value={
            "error": {
                "key": "unauthorized",
                "message": "Unauthorized"
            }
        })
        
        adapter._client = MagicMock()
        adapter._client.post = AsyncMock(return_value=mock_response)
        
        with pytest.raises(PiHoleAuthError):
            await adapter._authenticate()
    
    @pytest.mark.asyncio
    async def test_authenticate_connection_error(self):
        """GIVEN an unreachable server
        WHEN _authenticate is called
        THEN raises PiHoleConnectionError
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://nonexistent:9999",
            password="any_password"
        )
        
        adapter._client = MagicMock()
        adapter._client.post = AsyncMock(side_effect=httpx.RequestError("Connection failed"))
        
        with pytest.raises(PiHoleConnectionError):
            await adapter._authenticate()
    
    @pytest.mark.asyncio
    async def test_authenticate_rate_limited(self):
        """GIVEN a rate-limited server
        WHEN _authenticate is called
        THEN raises PiHoleRateLimitError
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://localhost:8088",
            password="any_password"
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.json = MagicMock(return_value={
            "error": {
                "key": "rate_limited",
                "message": "Too many requests"
            }
        })
        
        adapter._client = MagicMock()
        adapter._client.post = AsyncMock(return_value=mock_response)
        
        with pytest.raises(PiHoleRateLimitError):
            await adapter._authenticate()
    
    @pytest.mark.asyncio
    async def test_empty_password_raises_error(self):
        """GIVEN an empty password
        WHEN _authenticate is called
        THEN raises PiHoleAuthError before network call
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://localhost:8088",
            password=""
        )
        
        with pytest.raises(PiHoleAuthError) as exc_info:
            await adapter._authenticate()
        
        assert "password" in str(exc_info.value).lower()


class TestPiHoleSessionManagement:
    """Tests for session lifecycle."""
    
    @pytest.mark.asyncio
    async def test_session_reuse(self):
        """GIVEN an authenticated adapter
        WHEN multiple requests are made
        THEN session is reused
        """
        adapter = PiHoleAPIAdapter(
            base_url="http://localhost:8088",
            password="test_password"
        )
        
        # Create a valid session
        adapter._session = PiHoleSession(
            sid="test-sid",
            csrf="test-csrf",
            validity=300,
            created_at=datetime.utcnow()
        )
        
        # Ensure session - should return existing session
        session = await adapter._ensure_session()
        
        assert session.sid == "test-sid"


class TestPiHoleAPIRequests:
    """Tests for authenticated API requests."""
    
    @pytest.mark.asyncio
    async def test_session_has_sid_and_csrf(self):
        """GIVEN a session
        WHEN created with sid and csrf
        THEN they are stored correctly
        """
        session = PiHoleSession(
            sid="test-sid",
            csrf="test-csrf",
            validity=300,
            created_at=datetime.utcnow()
        )
        
        assert session.sid == "test-sid"
        assert session.csrf == "test-csrf"
