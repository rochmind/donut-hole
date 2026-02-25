"""AutoDecisionRule model for automatic decision rules."""
from sqlalchemy import Boolean, CheckConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDMixin


class AutoDecisionRule(Base, UUIDMixin):
    """Automatic decision rules based on category and confidence."""

    __tablename__ = "auto_decision_rules"

    # Fields
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    min_confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Table args
    __table_args__ = (
        UniqueConstraint("category", name="uq_auto_decision_category"),
        CheckConstraint("min_confidence >= 0 AND min_confidence <= 100", name="ck_confidence_range"),
        CheckConstraint("action IN ('block', 'approve')", name="ck_action_values"),
    )

    def __repr__(self) -> str:
        return f"<AutoDecisionRule(category={self.category}, action={self.action})>"
