"""Decision schemas for request/response validation."""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ActionEnum(str, Enum):
    """Decision actions."""

    BLOCK = "block"
    ALLOW = "allow"
    APPROVE = "approve"
    SKIP = "skip"
    PENDING = "pending"


class DecisionCreate(BaseModel):
    """Schema for creating a decision."""

    domain_id: Optional[UUID] = None  # Optional - can be in URL path
    action: str = Field(..., description="Action: block, approve, or skip")

    @field_validator("action")
    @classmethod
    def validate_action(cls, value: str) -> str:
        """Validate decision action value."""
        normalized = value.lower().strip()
        try:
            ActionEnum(normalized)
        except ValueError as exc:
            allowed = ", ".join(action.value for action in ActionEnum)
            raise ValueError(f"Invalid action: {value}. Must be one of: {allowed}") from exc
        return normalized

    @property
    def action_enum(self) -> ActionEnum:
        """Convert string action to enum."""
        return ActionEnum(self.action.lower())


class DecisionResponse(BaseModel):
    """Schema for decision response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    domain_id: UUID
    domain_name: Optional[str] = None
    action: ActionEnum
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None


class DecisionList(BaseModel):
    """Schema for paginated decision list."""

    items: List[DecisionResponse]
    pagination: dict


class DecisionWithDomain(DecisionResponse):
    """Decision response with domain details."""

    domain_name: str
