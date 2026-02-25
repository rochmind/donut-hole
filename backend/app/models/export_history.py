"""ExportHistory model for tracking export runs."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDMixin


class ExportHistory(Base, UUIDMixin):
    """History of export runs."""

    __tablename__ = "export_history"

    # Fields
    scheduled_export_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("scheduled_exports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    domain_count: Mapped[int] = mapped_column(Integer, nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<ExportHistory(id={self.id}, domain_count={self.domain_count})>"
