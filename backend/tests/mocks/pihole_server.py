"""
Mock Pi-hole v6 API server for testing.
"""
import asyncio
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from httpx import Request, Response


class MockPiHoleServer:
    """Mock Pi-hole v6 API server for testing."""
    
    def __init__(
        self,
        port: int = 8088,
        password: str = "test_password",
        valid_session_sid: str = "test-sid-valid",
    ):
        self.port = port
        self.password = password
        self.valid_session_sid = valid_session_sid
        self.csrf = "test-csrf-token"
        self.validity = 300
        self.auth_call_count = 0
        self.queries = [
            [1234567890, 1000, "A", 2, "example.com", "192.168.1.1", None],
            [1234567891, 2000, "AAAA", 2, "test.com", "192.168.1.2", None],
            [1234567892, 3000, "A", 2, "example.com", "192.168.1.1", None],
            [1234567893, 4000, "A", 6, "ads.google.com", "192.168.1.3", None],
        ]
        self.sessions = {}
        self._should_expire_after_calls = None
        self._call_count = 0
        self._rate_limit = False
        self._always_401 = False
        self.last_request = None
    
    def set_password(self, password: str):
        """Set the password for authentication."""
        self.password = password
    
    def set_queries(self, queries: list):
        """Set the mock query data."""
        self.queries = queries
    
    def clear_queries(self):
        """Clear all mock query data."""
        self.queries = []
    
    def expire_session_after_calls(self, count: int):
        """Simulate session expiry after a certain number of calls."""
        self._should_expire_after_calls = count
    
    def set_rate_limit(self, enabled: bool):
        """Simulate rate limiting."""
        self._rate_limit = enabled
    
    def always_return_401(self, enabled: bool):
        """Always return 401 for testing."""
        self._always_401 = enabled
    
    async def authenticate(self, request: Request) -> Response:
        """Handle POST /api/auth"""
        self.auth_call_count += 1
        
        if self._rate_limit:
            return Response(
                status_code=429,
                json={
                    "error": {
                        "key": "rate_limited",
                        "message": "Too many requests",
                        "hint": None
                    }
                }
            )
        
        # Check password
        try:
            body = request.json()
            provided_password = body.get("password", "")
        except Exception:
            provided_password = ""
        
        if provided_password != self.password:
            return Response(
                status_code=401,
                json={
                    "error": {
                        "key": "unauthorized",
                        "message": "Unauthorized",
                        "hint": "Invalid password"
                    }
                }
            )
        
        # Return session
        return Response(
            status_code=200,
            json={
                "session": {
                    "sid": self.valid_session_sid,
                    "csrf": self.csrf,
                    "validity": self.validity
                }
            }
        )
    
    async def get_queries(self, request: Request) -> Response:
        """Handle GET /api/queries"""
        self._call_count += 1
        
        # Check session expiry
        if self._should_expire_after_calls and self._call_count > self._should_expire_after_calls:
            return Response(
                status_code=401,
                json={
                    "error": {
                        "key": "unauthorized",
                        "message": "Session expired",
                        "hint": None
                    }
                }
            )
        
        if self._always_401:
            return Response(
                status_code=401,
                json={
                    "error": {
                        "key": "unauthorized",
                        "message": "Unauthorized",
                        "hint": None
                    }
                }
            )
        
        # Validate SID
        sid = request.headers.get("X-FTL-SID") or request.url.params.get("sid")
        if sid != self.valid_session_sid:
            return Response(
                status_code=401,
                json={
                    "error": {
                        "key": "unauthorized",
                        "message": "Invalid session",
                        "hint": None
                    }
                }
            )
        
        # Return queries
        return Response(
            status_code=200,
            json={"data": self.queries}
        )
    
    async def handle_request(self, request: Request) -> Response:
        """Route requests to appropriate handlers."""
        self.last_request = request
        
        path = request.url.path
        method = request.method
        
        if path == "/api/auth" and method == "POST":
            return await self.authenticate(request)
        elif path == "/api/queries" and method == "GET":
            return await self.get_queries(request)
        
        return Response(status_code=404, json={"error": "Not found"})


# Global mock instance for fixtures
_mock_server = None


def get_mock_server() -> MockPiHoleServer:
    """Get the global mock server instance."""
    global _mock_server
    if _mock_server is None:
        _mock_server = MockPiHoleServer()
    return _mock_server


def reset_mock_server():
    """Reset the mock server for fresh tests."""
    global _mock_server
    _mock_server = MockPiHoleServer()
