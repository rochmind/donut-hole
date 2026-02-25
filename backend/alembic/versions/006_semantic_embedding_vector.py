"""Add semantic embedding vector column and index

Revision ID: 006_semantic_embedding_vector
Revises: 005_add_domain_count
Create Date: 2026-02-22

This migration adds a properly typed pgvector column for semantic embeddings,
enabling efficient vector similarity search. The existing 'embedding' text column
is preserved for backward compatibility during rollout.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "006_semantic_embedding_vector"
down_revision: Union[str, None] = "005_add_domain_count"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add embedding_vector column with vector type and similarity index."""
    # Add vector column (1536 dimensions for OpenAI-compatible embeddings)
    # Using raw SQL since SQLAlchemy doesn't natively support pgvector type
    op.execute(
        """
        ALTER TABLE classifications
        ADD COLUMN embedding_vector vector(1536)
        """
    )

    # Create HNSW index for efficient similarity search
    # Using cosine distance operator (<=>) for semantic similarity
    # HNSW parameters: m=16 (connections), ef_construction=64 (build quality)
    op.execute(
        """
        CREATE INDEX ix_classifications_embedding_vector
        ON classifications
        USING hnsw (embedding_vector vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )


def downgrade() -> None:
    """Remove vector column and index."""
    op.execute("DROP INDEX IF EXISTS ix_classifications_embedding_vector")
    op.execute("ALTER TABLE classifications DROP COLUMN IF EXISTS embedding_vector")
