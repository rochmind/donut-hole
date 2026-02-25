"""Base adapter interface for Pi-hole integration."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class DomainInfo:
    """Domain information from Pi-hole."""

    domain: str
    first_seen: datetime
    last_seen: datetime
    query_count: int


@dataclass
class DeviceInfo:
    """Device information from Pi-hole."""

    device_name: str
    domain: str
    query_count: int
    first_seen: datetime
    last_seen: datetime


class PiHoleAdapterProtocol(Protocol):
    """Protocol for Pi-hole adapters."""

    async def get_all_domains(self) -> list[DomainInfo]:
        """Get all domains from Pi-hole."""
        ...

    async def get_domains_by_status(self, status: str = "allowed") -> list[DomainInfo]:
        """Get domains by status (allowed/blocked)."""
        ...

    async def get_devices(self) -> list[str]:
        """Get all devices from Pi-hole."""
        ...

    async def get_device_domains(self, device: str) -> list[DeviceInfo]:
        """Get domains queried by a specific device."""
        ...

    async def get_query_timeline(
        self, domain: str, period: str = "day"
    ) -> list[dict]:
        """Get query timeline for a domain."""
        ...
