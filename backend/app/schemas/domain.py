"""Domain schemas for request/response validation."""

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DomainCreate(BaseModel):
    """Schema for creating a new domain."""

    name: str = Field(..., max_length=255)
    root_domain: str = Field(..., max_length=255)
    first_seen: datetime
    last_seen: datetime
    query_count: int = Field(default=1, ge=0)
    query_trend: str = Field(default="stable")
    source: str = Field(..., max_length=50)


class ClassificationInfo(BaseModel):
    """Classification info embedded in domain response."""

    model_config = ConfigDict(from_attributes=True)

    category: str
    confidence: int
    reasoning: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None


class DecisionInfo(BaseModel):
    """Decision info embedded in domain response."""

    model_config = ConfigDict(from_attributes=True)

    action: str
    reason: Optional[str] = None
    decided_at: Optional[datetime] = None


class SimilarDomainRow(BaseModel):
    """Similar domain row used for enrichment payload."""

    model_config = ConfigDict(from_attributes=True)

    domain: str
    category: Optional[str] = None
    confidence: Optional[int] = None
    score: int


class DeviceQueryRow(BaseModel):
    """Device query row used for enrichment payload."""

    model_config = ConfigDict(from_attributes=True)

    device_name: str
    query_count: int
    first_seen: datetime
    last_seen: datetime


class QueryTimelineRow(BaseModel):
    """Query timeline row used for enrichment payload."""

    model_config = ConfigDict(from_attributes=True)

    period_start: datetime
    period_type: Literal["hour", "day"]
    query_count: int


class DomainResponse(BaseModel):
    """Schema for domain response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    root_domain: str
    first_seen: datetime
    last_seen: datetime
    query_count: int
    query_trend: str
    source: str
    created_at: datetime
    classification: Optional[ClassificationInfo] = None
    decision: Optional[DecisionInfo] = None
    similar_domains: list[SimilarDomainRow] = Field(default_factory=list)
    device_queries: list[DeviceQueryRow] = Field(default_factory=list)
    query_timelines: list[QueryTimelineRow] = Field(default_factory=list)


class DomainList(BaseModel):
    """Paginated list of domains."""

    items: list[DomainResponse]
    pagination: dict
    groups: Optional[list[dict]] = None


class DomainBulkDecision(BaseModel):
    """Schema for bulk domain decisions."""

    domain_ids: list[UUID] = Field(..., min_items=1)
    action: Literal["block", "allow"]


class DomainBulkDecisionResponse(BaseModel):
    """Response for bulk decision operation."""

    updated: int


class DomainBulkCategory(BaseModel):
    """Schema for bulk domain category update."""

    domain_ids: list[UUID] = Field(..., min_items=1)
    category: str = Field(..., min_length=1)
