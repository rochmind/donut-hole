"""Stats schemas for statistics responses."""

from typing import Mapping

from pydantic import BaseModel


class TopDevice(BaseModel):
    """Top device by query count."""

    device_name: str
    query_count: int
    unique_domains: int


class StatsResponse(BaseModel):
    """Statistics response schema."""

    total_domains: int
    pending_review: int
    pending_analysis: int = 0
    by_category: Mapping[str, int]
    by_decision: Mapping[str, int]
    top_devices: list[TopDevice]
