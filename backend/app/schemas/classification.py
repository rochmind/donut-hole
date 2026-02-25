"""Classification schemas for request/response validation."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryEnum(str, Enum):
    """Domain categories."""

    ADS = "Ads"
    TRACKERS = "Trackers"
    PORN = "Porn"
    MALICIOUS = "Malicious"
    PHISHING = "Phishing"
    AMBIGUOUS = "Ambiguous"
    LEGITIMATE = "Legitimate"


class ClassificationCreate(BaseModel):
    """Schema for creating a classification."""

    domain_id: UUID
    category: CategoryEnum
    confidence: int = Field(..., ge=0, le=100)
    reasoning: str
    llm_provider: str = Field(..., max_length=50)
    llm_model: str = Field(..., max_length=100)


class ClassificationResponse(BaseModel):
    """Schema for classification response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    domain_id: UUID
    category: CategoryEnum
    confidence: int
    reasoning: str
    llm_provider: str
    llm_model: str
    created_at: datetime


class ClassifyDomainResponse(BaseModel):
    """Response after triggering classification."""

    classification: ClassificationResponse
    message: str = "Domain classified successfully"


class SimilarDomain(BaseModel):
    """Similar domain found via vector search."""

    domain: str
    category: CategoryEnum
    confidence: int
    similarity: float
