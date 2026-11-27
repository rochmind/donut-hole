"""Auto-decision service for applying automatic decisions based on rules."""
import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auto_decision_rule import AutoDecisionRule
from app.models.classification import Classification
from app.models.decision import Decision

logger = logging.getLogger(__name__)


class AutoDecisionService:
    """Service for applying automatic decisions based on classification rules."""

    async def apply_auto_decisions(self, db: AsyncSession) -> int:
        """Apply automatic decisions based on configured rules.
        
        Returns the number of auto-decisions made.
        """
        # Get all active rules
        result = await db.execute(
            select(AutoDecisionRule).where(AutoDecisionRule.is_active == True)
        )
        rules = result.scalars().all()

        if not rules:
            logger.info("No active auto-decision rules found")
            return 0

        decisions_made = 0

        for rule in rules:
            # Find classifications matching this rule that don't have decisions
            query = (
                select(Classification)
                .where(Classification.category == rule.category)
                .where(Classification.confidence >= rule.min_confidence)
            )
            result = await db.execute(query)
            classifications = result.scalars().all()

            for classification in classifications:
                # Check if decision already exists
                existing_result = await db.execute(
                    select(Decision).where(Decision.domain_id == classification.domain_id)
                )
                existing_decision = existing_result.scalar_one_or_none()

                if not existing_decision:
                    # Create auto-decision
                    decision = Decision(
                        domain_id=classification.domain_id,
                        action="allow" if rule.action == "approve" else rule.action,
                    )
                    db.add(decision)
                    decisions_made += 1
                    logger.info(
                        f"Auto-decision created: domain {classification.domain_id} "
                        f"-> {rule.action} (category={rule.category}, "
                        f"confidence={classification.confidence})"
                    )

        if decisions_made > 0:
            await db.commit()

        return decisions_made


# Global service instance
_auto_decision_service: Optional[AutoDecisionService] = None


def get_auto_decision_service() -> AutoDecisionService:
    """Get the global auto-decision service instance."""
    global _auto_decision_service
    if _auto_decision_service is None:
        _auto_decision_service = AutoDecisionService()
    return _auto_decision_service
