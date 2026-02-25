"""DeviceQueries model for tracking device-specific domain queries."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class DeviceQueries(Base, UUIDMixin):
    """Track which devices queried a specific domain."""

    __tablename__ = "device_queries"

    # Fields
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    device_name: Mapped[str] = mapped_column(String(255), nullable=False)
    query_count: Mapped[int] = mapped_column(Integer, default=1)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Relationship
    domain: Mapped["Domain"] = relationship("Domain", back_populates="device_queries")

    # Table args
    __table_args__ = (
        UniqueConstraint("domain_id", "device_name", name="uq_device_queries_domain_device"),
    )

    def __repr__(self) -> str:
        return f"<DeviceQueries(domain={self.domain_id}, device={self.device_name})>"
