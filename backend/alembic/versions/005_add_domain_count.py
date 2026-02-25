"""Add domain count to LLM usage

Revision ID: 005_add_domain_count
Revises: 004_domain_sorting_indexes
Create Date: 2026-02-22

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "005_add_domain_count"
down_revision: Union[str, None] = "004_domain_sorting_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "llm_usages" not in inspector.get_table_names():
        op.create_table(
            "llm_usages",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("provider", sa.String(length=50), nullable=False),
            sa.Column("model", sa.String(length=100), nullable=False),
            sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("input_cost", sa.Float(), nullable=False, server_default="0"),
            sa.Column("output_cost", sa.Float(), nullable=False, server_default="0"),
            sa.Column("total_cost", sa.Float(), nullable=False, server_default="0"),
            sa.Column("domain_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("domain_count", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_llm_usages_provider", "llm_usages", ["provider"], unique=False)
        op.create_index("ix_llm_usages_domain_id", "llm_usages", ["domain_id"], unique=False)
    else:
        columns = {c["name"] for c in inspector.get_columns("llm_usages")}
        if "domain_count" not in columns:
            op.add_column("llm_usages", sa.Column("domain_count", sa.Integer(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "llm_usages" not in inspector.get_table_names():
        return

    columns = {c["name"] for c in inspector.get_columns("llm_usages")}
    if "domain_count" in columns:
        op.drop_column("llm_usages", "domain_count")
