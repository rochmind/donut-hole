"""Domain model for tracking DNS queries."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Domain(Base, UUIDMixin, TimestampMixin):
    """Domain model representing a DNS domain from Pi-hole."""

    __tablename__ = "domains"

    # Fields
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    root_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    query_count: Mapped[int] = mapped_column(Integer, default=1)
    query_trend: Mapped[str] = mapped_column(String(20), default="stable")
    source: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relationships
    classification: Mapped[Optional["Classification"]] = relationship(
        "Classification", back_populates="domain", uselist=False, cascade="all, delete-orphan"
    )
    decision: Mapped[Optional["Decision"]] = relationship(
        "Decision", back_populates="domain", uselist=False, cascade="all, delete-orphan"
    )
    device_queries: Mapped[list["DeviceQueries"]] = relationship(
        "DeviceQueries", back_populates="domain", cascade="all, delete-orphan"
    )
    query_timelines: Mapped[list["QueryTimeline"]] = relationship(
        "QueryTimeline", back_populates="domain", cascade="all, delete-orphan"
    )
    classification_queue: Mapped[Optional["ClassificationQueue"]] = relationship(
        "ClassificationQueue", back_populates="domain", uselist=False, cascade="all, delete-orphan"
    )

    # Table args
    __table_args__ = (
        UniqueConstraint("name", name="uq_domain_name"),
        Index("idx_domains_root_domain", "root_domain"),
        Index("idx_domains_query_count", "query_count"),
        Index("idx_domains_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Domain(id={self.id}, name={self.name})>"
