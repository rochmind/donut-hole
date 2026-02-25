"""Model for aggregated daily query statistics."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String, UniqueConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DailyQueryStats(Base):
    """Per-category daily aggregates for dashboard statistics."""

    __tablename__ = "daily_query_stats"

    day: Mapped[date] = mapped_column(Date, nullable=False, primary_key=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, primary_key=True)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_domains: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("day", "category", name="uq_daily_query_stats_day_category"),
        Index("ix_daily_query_stats_day", "day"),
        Index("ix_daily_query_stats_category", "category"),
    )

    def __repr__(self) -> str:
        return f"<DailyQueryStats(day={self.day}, category={self.category})>"
