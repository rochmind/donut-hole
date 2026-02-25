"""Add domain sorting indexes

Revision ID: 004_domain_sorting_indexes
Revises: 003_seed_auto_decision_rules
Create Date: 2026-02-21

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "004_domain_sorting_indexes"
down_revision: Union[str, None] = "003_seed_auto_decision_rules"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("idx_domains_query_count", "domains", ["query_count"])
    op.create_index("idx_domains_created_at", "domains", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_domains_created_at", table_name="domains")
    op.drop_index("idx_domains_query_count", table_name="domains")
