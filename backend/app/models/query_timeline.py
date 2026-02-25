"""QueryTimeline model for aggregated query statistics."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class QueryTimeline(Base, UUIDMixin):
    """Aggregated query statistics over time."""

    __tablename__ = "query_timelines"

    # Fields
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_type: Mapped[str] = mapped_column(String(10), nullable=False)  # 'day' or 'hour'
    query_count: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationship
    domain: Mapped["Domain"] = relationship("Domain", back_populates="query_timelines")

    # Table args
    __table_args__ = (
        UniqueConstraint(
            "domain_id", "period_start", "period_type", name="uq_timeline_domain_period"
        ),
    )

    def __repr__(self) -> str:
        return f"<QueryTimeline(domain={self.domain_id}, period={self.period_start})>"
