"""Add pgvector extension and embedding column

Revision ID: 002_pgvector
Revises: 001_initial
Create Date: 2026-02-20

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "002_pgvector"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add embedding column to classifications table as text.
    # Vector indexing is intentionally deferred until embedding storage is standardized.
    op.add_column("classifications", sa.Column("embedding", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("classifications", "embedding")
