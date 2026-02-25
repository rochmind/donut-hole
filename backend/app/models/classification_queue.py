"""ClassificationQueue model for managing classification tasks."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class ClassificationQueue(Base, UUIDMixin):
    """Queue for managing domain classification tasks."""

    __tablename__ = "classification_queue"

    # Fields
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationship
    domain: Mapped["Domain"] = relationship("Domain", back_populates="classification_queue")

    # Table args
    __table_args__ = (
        UniqueConstraint("domain_id", name="uq_queue_domain_id"),
    )

    def __repr__(self) -> str:
        return f"<ClassificationQueue(domain={self.domain_id}, status={self.status})>"
