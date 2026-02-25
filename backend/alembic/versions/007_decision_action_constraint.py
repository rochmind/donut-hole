"""Add decision action constraint and index

Revision ID: 007_decision_action_constraint
Revises: 006_semantic_embedding_vector
Create Date: 2026-02-23
"""

from alembic import op


revision = "007_decision_action_constraint"
down_revision = "006_semantic_embedding_vector"


def upgrade() -> None:
    # Add CHECK constraint for action values
    op.execute("""
        ALTER TABLE decisions
        ADD CONSTRAINT chk_decision_action
        CHECK (action IN ('block', 'allow', 'unknown'))
    """)

    # Add index for gravity query path
    op.create_index(
        "ix_decisions_action",
        "decisions",
        ["action"],
    )


def downgrade() -> None:
    op.drop_index("ix_decisions_action", table_name="decisions")
    op.execute("""
        ALTER TABLE decisions
        DROP CONSTRAINT IF EXISTS chk_decision_action
    """)
