"""Config schemas for LLM configuration."""
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LLMConfigCreate(BaseModel):
    """Schema for creating LLM config."""

    provider: str = Field(..., max_length=50)
    api_key_encrypted: Optional[str] = None
    model: str = Field(..., max_length=100)
    base_url: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = True
    priority: int = 0


class LLMConfigResponse(BaseModel):
    """Schema for LLM config response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    model: str
    base_url: Optional[str]
    is_active: bool
    priority: int
