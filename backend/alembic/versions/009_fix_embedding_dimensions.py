"""Fix embedding vector dimensions to 384 for all-minilm:33m.

Revision ID: 009_fix_embedding_dimensions
Revises: 008_daily_query_stats
Create Date: 2026-02-23

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "009_fix_embedding_dimensions"
down_revision: Union[str, None] = "008_daily_query_stats"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Change embedding_vector column from 1536 to 384 dimensions."""
    # Drop the index first
    op.execute("DROP INDEX IF EXISTS ix_classifications_embedding_vector")
    
    # Drop the column
    op.execute("ALTER TABLE classifications DROP COLUMN IF EXISTS embedding_vector")
    
    # Recreate with 384 dimensions
    op.execute(
        """
        ALTER TABLE classifications
        ADD COLUMN embedding_vector vector(384)
        """
    )
    
    # Recreate the HNSW index
    op.execute(
        """
        CREATE INDEX ix_classifications_embedding_vector
        ON classifications
        USING hnsw (embedding_vector vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )


def downgrade() -> None:
    """Revert to 1536 dimensions."""
    op.execute("DROP INDEX IF EXISTS ix_classifications_embedding_vector")
    op.execute("ALTER TABLE classifications DROP COLUMN IF EXISTS embedding_vector")
    op.execute(
        """
        ALTER TABLE classifications
        ADD COLUMN embedding_vector vector(1536)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_classifications_embedding_vector
        ON classifications
        USING hnsw (embedding_vector vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )