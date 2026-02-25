"""Export schemas for export functionality."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ExportCreate(BaseModel):
    """Schema for creating an export."""

    format: str = Field(..., pattern="^(hosts)$", description="Export format: hosts")
    action: Optional[str] = Field(None, description="Filter by action: block, allow")
    category: Optional[str] = Field(None, description="Filter by category")


class ExportResponse(BaseModel):
    """Schema for export response."""

    download_url: str
    domain_count: int
    format: str


class ScheduledExportCreate(BaseModel):
    """Schema for creating scheduled export."""

    name: str = Field(..., max_length=100)
    schedule_cron: str = Field(..., max_length=100)
    format: str = Field(default="hosts", pattern="^(hosts)$")
    destination_path: Optional[str] = None
    is_active: bool = True


class ScheduledExportResponse(BaseModel):
    """Schema for scheduled export response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    schedule_cron: str
    format: str
    destination_path: Optional[str]
    last_run: Optional[datetime]
    last_domain_count: Optional[int]
    is_active: bool


class ExportHistoryResponse(BaseModel):
    """Schema for export history response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scheduled_export_id: Optional[UUID]
    domain_count: int
    file_path: Optional[str]
    created_at: datetime
