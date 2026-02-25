"""Decision model for user domain decisions."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class Decision(Base, UUIDMixin):
    """User decision for a domain (block/approve/skip)."""

    __tablename__ = "decisions"

    # Fields
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationship
    domain: Mapped["Domain"] = relationship("Domain", back_populates="decision")

    # Table args
    __table_args__ = (
        UniqueConstraint("domain_id", name="uq_decision_domain_id"),
    )

    def __repr__(self) -> str:
        return f"<Decision(id={self.id}, action={self.action})>"
