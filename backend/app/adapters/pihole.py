"""Pi-hole API adapter for domain ingestion with v6 session-based auth."""
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

import httpx

from app.adapters.base import DeviceInfo, DomainInfo, PiHoleAdapterProtocol
from app.config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Custom Exceptions
# ============================================================================

class PiHoleError(Exception):
    """Base exception for Pi-hole errors."""
    pass


class PiHoleAuthError(PiHoleError):
    """Authentication failed (invalid credentials)."""
    pass


class PiHoleConnectionError(PiHoleError):
    """Cannot connect to Pi-hole server."""
    pass


class PiHoleRateLimitError(PiHoleError):
    """Rate limited by Pi-hole."""
    pass


class PiHoleAPIError(PiHoleError):
    """Pi-hole API returned an error."""
    pass


# ============================================================================
# Session Data Structure
# ============================================================================

@dataclass
class PiHoleSession:
    """Pi-hole API session data."""
    sid: str
    csrf: str
    validity: int
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def expires_at(self) -> datetime:
        """Calculate session expiration time."""
        return self.created_at + timedelta(seconds=self.validity)

    def is_expired(self, buffer_seconds: int = 30) -> bool:
        """Check if session has expired (with buffer)."""
        return datetime.utcnow() > (self.expires_at - timedelta(seconds=buffer_seconds))


# ============================================================================
# Adapter Implementation
# ============================================================================

class PiHoleAPIAdapter(PiHoleAdapterProtocol):
    """Pi-hole API v6 adapter with session-based authentication."""

    _shared_sessions: dict[str, PiHoleSession] = {}
    _rate_limited_until: dict[str, datetime] = {}

    def __init__(
        self,
        base_url: Optional[str] = None,
        password: Optional[str] = None,
        session_buffer_seconds: int = 30,
        max_retries: int = 3
    ):
        """Initialize the adapter.

        Args:
            base_url: Pi-hole URL (e.g., "http://192.168.1.1:80")
            password: Pi-hole password (web or app password)
            session_buffer_seconds: Re-auth this many seconds before expiry
            max_retries: Maximum re-auth attempts on 401
        """
        self.base_url = base_url or settings.pihole_url
        self.password = password or settings.pihole_password
        self.session_buffer_seconds = session_buffer_seconds
        self.max_retries = max_retries

        logger.info(f"PiHoleAPIAdapter initialized with base_url={self.base_url}")
        logger.info(f"Pi-hole password present: {bool(self.password)}")

        self._session: Optional[PiHoleSession] = PiHoleAPIAdapter._shared_sessions.get(self.base_url)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=30.0,
            )
        return self._client

    async def _authenticate(self) -> PiHoleSession:
        """Authenticate with Pi-hole and obtain session.

        Raises:
            PiHoleAuthError: If authentication fails
            PiHoleConnectionError: If cannot connect to Pi-hole
        """
        if not self.password:
            raise PiHoleAuthError("Pi-hole password is empty. Set PIHOLE_PASSWORD in environment.")

        client = await self._get_client()
        cached = PiHoleAPIAdapter._shared_sessions.get(self.base_url)
        if cached and not cached.is_expired(self.session_buffer_seconds):
            self._session = cached
            return self._session
        blocked_until = PiHoleAPIAdapter._rate_limited_until.get(self.base_url)
        if blocked_until and datetime.utcnow() < blocked_until:
            secs = int((blocked_until - datetime.utcnow()).total_seconds()) + 1
            raise PiHoleRateLimitError(f"Pi-hole auth rate-limited; cooling down for {secs}s")
        logger.info("Pi-hole: Authenticating...")

        try:
            response = await client.post(
                "/api/auth",
                json={"password": self.password}
            )
        except httpx.RequestError as e:
            logger.error(f"Pi-hole connection error during auth: {e}")
            raise PiHoleConnectionError(f"Cannot connect to Pi-hole: {e}")

        if response.status_code == 401:
            logger.error("Pi-hole authentication failed: Invalid password")
            raise PiHoleAuthError("Invalid Pi-hole password")
        elif response.status_code == 429:
            PiHoleAPIAdapter._rate_limited_until[self.base_url] = datetime.utcnow() + timedelta(seconds=65)
            logger.error("Pi-hole rate limited during auth; cooling down for 65s")
            raise PiHoleRateLimitError("Too many authentication attempts. Cooling down for 65s.")
        elif response.status_code not in (200, 201):
            logger.error(f"Pi-hole auth failed with status {response.status_code}: {response.text}")
            raise PiHoleAPIError(f"Authentication failed: {response.status_code}")

        try:
            data = response.json()
        except Exception as e:
            logger.error(f"Pi-hole auth: Invalid JSON response: {e}")
            raise PiHoleAPIError(f"Invalid response from Pi-hole: {e}")

        if "error" in data:
            error_info = data.get("error", {})
            logger.error(f"Pi-hole auth error: {error_info}")
            raise PiHoleAuthError(f"Authentication failed: {error_info.get('message', 'Unknown error')}")

        session_data = data.get("session", {})
        if not session_data:
            logger.error(f"Pi-hole auth: No session in response: {data}")
            raise PiHoleAPIError("No session data in authentication response")

        session = PiHoleSession(
            sid=session_data.get("sid", ""),
            csrf=session_data.get("csrf", ""),
            validity=session_data.get("validity", 300),
            created_at=datetime.utcnow()
        )

        PiHoleAPIAdapter._shared_sessions[self.base_url] = session
        self._session = session
        logger.info(f"Pi-hole session created and cached, expires in {session.validity}s")
        return session

    async def _ensure_session(self) -> PiHoleSession:
        """Ensure we have a valid session, re-authenticating if needed."""
        if self._session is None or self._session.is_expired(self.session_buffer_seconds):
            logger.debug("Pi-hole: No valid session, authenticating...")
            self._session = await self._authenticate()
        return self._session

    async def _request(
        self,
        endpoint: str,
        method: str = "GET",
        params: Optional[dict] = None,
        json_data: Optional[dict] = None,
        _retry_count: int = 0
    ) -> dict:
        """Make authenticated request to Pi-hole API.

        Automatically handles session expiration and re-authentication.
        """
        session = await self._ensure_session()
        client = await self._get_client()

        headers = {
            "X-FTL-SID": session.sid,
            "X-FTL-CSRF": session.csrf,
        }

        url = f"/api/{endpoint}"
        logger.info(f"Pi-hole API request: {method} {url}")

        try:
            if method == "GET":
                response = await client.get(url, headers=headers, params=params)
            elif method == "POST":
                response = await client.post(url, headers=headers, json=json_data)
            elif method == "DELETE":
                response = await client.delete(url, headers=headers)
            else:
                raise ValueError(f"Unsupported method: {method}")

            logger.info(f"Pi-hole API response status: {response.status_code}")

            # Handle session expiration - re-auth and retry
            if response.status_code == 401 and _retry_count < self.max_retries:
                logger.warning("Pi-hole: Session expired, re-authenticating...")
                PiHoleAPIAdapter._shared_sessions.pop(self.base_url, None)
                self._session = None  # Force re-auth
                return await self._request(
                    endpoint, method, params, json_data, _retry_count + 1
                )

            response.raise_for_status()
            data = response.json()
            logger.info(f"Pi-hole API response keys: {list(data.keys()) if isinstance(data, dict) else 'not dict'}")
            return data

        except httpx.HTTPStatusError as e:
            logger.error(f"Pi-hole API HTTP error: {e.response.status_code} - {e.response.text}")
            raise PiHoleAPIError(f"Pi-hole API error: {e}")
        except httpx.RequestError as e:
            logger.error(f"Pi-hole connection error: {e}")
            raise PiHoleConnectionError(f"Cannot connect to Pi-hole: {e}")

    async def close(self):
        """Close HTTP client and invalidate session."""
        if self._client:
            await self._client.aclose()
            self._client = None
        self._session = None
        logger.info("Pi-hole adapter closed")

    async def get_all_domains(
        self,
        from_time: Optional[datetime] = None,
        until_time: Optional[datetime] = None,
        limit: int = 100000
    ) -> list[DomainInfo]:
        """Get all domains from Pi-hole query log.

        Args:
            from_time: Start of time range (default: 24 hours ago)
            until_time: End of time range (default: now)
            limit: Maximum results to return
        """
        # Default to last 24 hours
        # Default: last 7 days instead of 24 hours for more data
        if from_time is None:
            from_time = datetime.now() - timedelta(days=7)
        if until_time is None:
            until_time = datetime.now()

        params = {
            "from": int(from_time.timestamp()),
            "until": int(until_time.timestamp()),
            "limit": limit,
        }

        data = await self._request("queries", params=params)

        # Parse response and deduplicate domains
        domains = []
        seen_domains = {}

        # Pi-hole v6 returns queries as objects in 'queries' field
        # Format: [{"id": 123, "time": 1771612219, "domain": "example.com", "client": {"ip": "..."}, ...}]
        queries = data.get("queries", data.get("data", []))
        logger.info(f"Pi-hole: Found {len(queries)} queries, processing domains...")

        ALLOWED_STATUSES = {"FORWARDED", "CACHE", "CACHE_STALE", "RETRIED", "RETRIED_DNSSEC"}

        for query in queries:
            # Handle both dict and array formats for backward compatibility
            if isinstance(query, dict):
                status = query.get("status")
                if status and status not in ALLOWED_STATUSES:
                    continue
                # Pi-hole v6 format: objects
                domain = query.get("domain")
                timestamp = query.get("time")
            else:
                # Legacy array format: [id, timestamp, type, status, domain, client, ...]
                if len(query) >= 5:
                    domain = query[4]
                    timestamp = query[1]
                else:
                    continue

            if not domain:
                continue

            try:
                timestamp = float(timestamp) if timestamp else 0
            except (ValueError, TypeError):
                timestamp = 0

            if domain not in seen_domains:
                seen_domains[domain] = {
                    "domain": domain,
                    "first_seen": datetime.fromtimestamp(timestamp),
                    "last_seen": datetime.fromtimestamp(timestamp),
                    "query_count": 1,
                }
            else:
                seen_domains[domain]["query_count"] += 1
                seen_domains[domain]["last_seen"] = datetime.fromtimestamp(timestamp)

        for info in seen_domains.values():
            domains.append(DomainInfo(**info))

        logger.info(f"Pi-hole: Returning {len(domains)} unique domains")
        return domains

    async def get_domains_by_status(self, status: str = "allowed") -> list[DomainInfo]:
        """Get domains by status (allowed/blocked)."""
        all_domains = await self.get_all_domains()

        # Get list of blocked domains
        try:
            data = await self._request("lists")
            # Pi-hole v6 returns {"lists": [{"domain": "...", ...}]}
            lists = data.get("lists", data.get("data", []))
            blocked_domains = {item.get("domain") for item in lists if item.get("domain")}
        except PiHoleError:
            blocked_domains = set()

        if status == "allowed":
            return [d for d in all_domains if d.domain not in blocked_domains]
        else:
            return [d for d in all_domains if d.domain in blocked_domains]

    async def get_all_device_domains(self, limit: int = 100000) -> list[DeviceInfo]:
        """Get all (device, domain) query counts in a single Pi-hole /api/queries call."""
        ALLOWED_STATUSES = {"FORWARDED", "CACHE", "CACHE_STALE", "RETRIED", "RETRIED_DNSSEC"}
        try:
            from_time = datetime.now() - timedelta(days=7)
            until_time = datetime.now()
            params = {
                "from": int(from_time.timestamp()),
                "until": int(until_time.timestamp()),
                "limit": limit,
            }
            data = await self._request("queries", params=params)
            device_domains: dict[tuple[str, str], dict] = {}

            for query in data.get("queries", data.get("data", [])):
                if isinstance(query, dict):
                    status = query.get("status")
                    if status and status not in ALLOWED_STATUSES:
                        continue
                    domain = query.get("domain")
                    timestamp = query.get("time")
                    client_info = query.get("client")
                    if isinstance(client_info, dict):
                        device = client_info.get("name") or client_info.get("ip")
                    else:
                        device = str(client_info) if client_info else None
                elif len(query) >= 6:
                    domain = query[4]
                    timestamp = query[1]
                    device = str(query[5]) if query[5] else None
                else:
                    continue

                if not domain or not device:
                    continue

                try:
                    timestamp = float(timestamp) if timestamp else 0
                except (ValueError, TypeError):
                    timestamp = 0

                key = (device, domain)
                dt = datetime.fromtimestamp(timestamp)
                if key not in device_domains:
                    device_domains[key] = {
                        "device_name": device,
                        "domain": domain,
                        "query_count": 1,
                        "first_seen": dt,
                        "last_seen": dt,
                    }
                else:
                    device_domains[key]["query_count"] += 1
                    if dt > device_domains[key]["last_seen"]:
                        device_domains[key]["last_seen"] = dt

            return [DeviceInfo(**info) for info in device_domains.values()]
        except PiHoleError:
            return []

    async def get_devices(self) -> list[str]:
        """Get all unique devices from recent Pi-hole queries."""
        items = await self.get_all_device_domains()
        return sorted({item.device_name for item in items})

    async def get_device_domains(self, device: str) -> list[DeviceInfo]:
        """Get domains queried by a specific device."""
        items = await self.get_all_device_domains()
        return [item for item in items if item.device_name == device]

    async def get_query_timeline(self, domain: str, period: str = "day") -> list[dict]:
        """Get query timeline for a domain."""
        # This would need to aggregate from the queries endpoint
        # Simplified implementation
        return []
