"""Create daily query stats table

Revision ID: 008_daily_query_stats
Revises: 007_decision_action_constraint
Create Date: 2026-02-24
"""

from alembic import op
import sqlalchemy as sa


revision = "008_daily_query_stats"
down_revision = "007_decision_action_constraint"


def upgrade() -> None:
    op.create_table(
        "daily_query_stats",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("unique_domains", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("day", "category", name="pk_daily_query_stats"),
        sa.UniqueConstraint("day", "category", name="uq_daily_query_stats_day_category"),
    )
    op.create_index("ix_daily_query_stats_day", "daily_query_stats", ["day"])
    op.create_index("ix_daily_query_stats_category", "daily_query_stats", ["category"])


def downgrade() -> None:
    op.drop_index("ix_daily_query_stats_category", table_name="daily_query_stats")
    op.drop_index("ix_daily_query_stats_day", table_name="daily_query_stats")
    op.drop_table("daily_query_stats")
