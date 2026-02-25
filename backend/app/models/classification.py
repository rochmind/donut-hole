"""Classification model for AI categorizations."""

import uuid
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.models.base import Base, TimestampMixin, UUIDMixin


class Classification(Base, UUIDMixin, TimestampMixin):
    """AI classification for a domain."""

    __tablename__ = "classifications"

    # Fields
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    llm_provider: Mapped[str] = mapped_column(String(50), nullable=False)
    llm_model: Mapped[str] = mapped_column(String(100), nullable=False)
    # Legacy embedding column (JSON string, deprecated in favor of embedding_vector)
    embedding: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Semantic embedding vector for similarity search (1536 dimensions for OpenAI-compatible)
    embedding_vector: Mapped[Optional[list[float]]] = mapped_column(
        Vector(settings.embedding_dimensions), nullable=True
    )

    # Relationship
    domain: Mapped["Domain"] = relationship("Domain", back_populates="classification")

    # Table args
    __table_args__ = (UniqueConstraint("domain_id", name="uq_classification_domain_id"),)

    def __repr__(self) -> str:
        return f"<Classification(id={self.id}, category={self.category}, confidence={self.confidence})>"
