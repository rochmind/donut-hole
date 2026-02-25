"""ScheduledExport model for scheduled export jobs."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ScheduledExport(Base, UUIDMixin, TimestampMixin):
    """Scheduled export configuration."""

    __tablename__ = "scheduled_exports"

    # Fields
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    schedule_cron: Mapped[str] = mapped_column(String(100), nullable=False)
    format: Mapped[str] = mapped_column(String(20), nullable=False, default="hosts")
    destination_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_run: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_domain_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    def __repr__(self) -> str:
        return f"<ScheduledExport(name={self.name}, cron={self.schedule_cron})>"
