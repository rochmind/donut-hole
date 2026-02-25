"""Cost schemas for tracking LLM usage expenses."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class ProviderCostBreakdown(BaseModel):
    """Provider-level cost summary."""

    model_config = ConfigDict(from_attributes=True)

    provider: str
    cost: float
    tokens: int


class ModelCostBreakdown(BaseModel):
    """Model-level cost summary."""

    model_config = ConfigDict(from_attributes=True)

    model: str
    provider: str
    cost: float
    tokens: int


class CostHistoryItem(BaseModel):
    """Daily cost aggregation."""

    model_config = ConfigDict(from_attributes=True)

    date: date
    total_cost: float
    by_provider: List[ProviderCostBreakdown]
    by_model: List[ModelCostBreakdown]


class CostHistoryPeriod(BaseModel):
    start: Optional[date] = None
    end: Optional[date] = None


class CostHistoryResponse(BaseModel):
    """Response envelope for the cost history endpoint."""

    model_config = ConfigDict(from_attributes=True)

    items: List[CostHistoryItem]
    total_cost: float
    period: CostHistoryPeriod
