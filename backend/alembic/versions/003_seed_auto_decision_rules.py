"""Seed auto-decision rules

Revision ID: 003_seed_auto_decision_rules
Revises: 002_pgvector
Create Date: 2026-02-20

"""

from typing import Sequence, Union

import uuid
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "003_seed_auto_decision_rules"
down_revision: Union[str, None] = "002_pgvector"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Auto-decision rules to seed
AUTO_DECISION_RULES = [
    {"category": "Malicious", "min_confidence": 80, "action": "block"},
    {"category": "Phishing", "min_confidence": 80, "action": "block"},
    {"category": "Trackers", "min_confidence": 90, "action": "block"},
    {"category": "Ads", "min_confidence": 90, "action": "block"},
]


def upgrade() -> None:
    """Insert default auto-decision rules."""
    conn = op.get_bind()
    for rule in AUTO_DECISION_RULES:
        conn.execute(
            sa.text(
                """
                INSERT INTO auto_decision_rules (id, category, min_confidence, action, is_active)
                VALUES (:id, :category, :min_confidence, :action, true)
                ON CONFLICT (category) DO NOTHING
            """
            ),
            {
                "id": str(uuid.uuid4()),
                "category": rule["category"],
                "min_confidence": rule["min_confidence"],
                "action": rule["action"],
            },
        )


def downgrade() -> None:
    """Remove auto-decision rules."""
    conn = op.get_bind()
    for rule in AUTO_DECISION_RULES:
        conn.execute(
            sa.text(
                """
                DELETE FROM auto_decision_rules
                WHERE category = :category
            """
            ),
            {"category": rule["category"]},
        )
