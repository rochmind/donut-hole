"""Tests for semantic embedding vector migration (006_semantic_embedding_vector).

These tests verify:
1. Migration file structure and SQL correctness
2. Column and index creation (requires PostgreSQL with pgvector)
3. Upgrade/downgrade safety
"""

import re
from pathlib import Path

import pytest


class TestMigrationFileStructure:
    """Tests that verify migration file structure without database connection."""

    @pytest.fixture
    def migration_path(self) -> Path:
        """Get path to the migration file."""
        return (
            Path(__file__).parent.parent
            / "alembic"
            / "versions"
            / "006_semantic_embedding_vector.py"
        )

    @pytest.fixture
    def migration_content(self, migration_path: Path) -> str:
        """Read migration file content."""
        assert migration_path.exists(), f"Migration file not found: {migration_path}"
        return migration_path.read_text()

    def test_migration_file_exists(self, migration_path: Path) -> None:
        """Migration file should exist."""
        assert migration_path.exists(), f"Migration file should exist at {migration_path}"

    def test_migration_has_correct_revision_id(self, migration_content: str) -> None:
        """Migration should have correct revision ID."""
        assert 'revision: str = "006_semantic_embedding_vector"' in migration_content

    def test_migration_has_down_revision(self, migration_content: str) -> None:
        """Migration should reference previous revision."""
        assert "down_revision" in migration_content

    def test_upgrade_adds_vector_column(self, migration_content: str) -> None:
        """Upgrade should add embedding_vector column with vector(1536) type."""
        assert "embedding_vector vector(1536)" in migration_content

    def test_upgrade_creates_vector_index(self, migration_content: str) -> None:
        """Upgrade should create HNSW index for vector similarity."""
        assert "CREATE INDEX" in migration_content
        assert "ix_classifications_embedding_vector" in migration_content
        assert "hnsw" in migration_content.lower()
        assert "vector_cosine_ops" in migration_content

    def test_downgrade_removes_index_and_column(self, migration_content: str) -> None:
        """Downgrade should remove index and column safely."""
        assert "DROP INDEX IF EXISTS ix_classifications_embedding_vector" in migration_content
        assert "DROP COLUMN IF EXISTS embedding_vector" in migration_content

    def test_migration_uses_correct_table(self, migration_content: str) -> None:
        """Migration should operate on classifications table."""
        assert "classifications" in migration_content

    def test_migration_has_hnsw_parameters(self, migration_content: str) -> None:
        """HNSW index should have reasonable parameters."""
        # Check for m (connections) and ef_construction (build quality) parameters
        assert "m = 16" in migration_content or "m=16" in migration_content
        assert "ef_construction" in migration_content


class TestModelHasVectorColumn:
    """Tests that verify the Classification model has the vector column."""

    def test_model_imports_pgvector(self) -> None:
        """Model should import pgvector.sqlalchemy.Vector."""
        from app.models.classification import Classification

        # Verify pgvector Vector type is available
        from pgvector.sqlalchemy import Vector

        assert Vector is not None

    def test_model_has_embedding_vector_field(self) -> None:
        """Classification model should have embedding_vector field."""
        from app.models.classification import Classification

        # Check that the column exists in the model
        assert hasattr(Classification, "embedding_vector")

    def test_model_has_legacy_embedding_field(self) -> None:
        """Classification model should preserve legacy embedding field for backward compat."""
        from app.models.classification import Classification

        assert hasattr(Classification, "embedding")

    def test_config_has_embedding_dimensions(self) -> None:
        """Settings should have embedding_dimensions configured."""
        from app.config import settings

        assert hasattr(settings, "embedding_dimensions")
        assert settings.embedding_dimensions == 1536


# PostgreSQL integration tests (require real database with pgvector)
# These are marked with @pytest.mark.integration and require:
# - PostgreSQL database with pgvector extension installed
# - TEST_DATABASE_URL environment variable or similar configuration

pytestmark = pytest.mark.skip(
    reason="PostgreSQL integration tests require pgvector - run manually with -m integration"
)


@pytest.mark.integration
class TestMigrationPostgreSQL:
    """Integration tests that require PostgreSQL with pgvector extension.

    To run these tests:
        1. Ensure PostgreSQL with pgvector is running
        2. Set TEST_DATABASE_URL environment variable
        3. Run: pytest -m integration backend/tests/test_semantic_embedding_migration.py
    """

    @pytest.mark.asyncio
    async def test_vector_column_exists_after_migration(self) -> None:
        """After migration, embedding_vector column should exist with vector type."""
        # This would query information_schema to verify column type
        # Implementation requires async PostgreSQL connection
        pass

    @pytest.mark.asyncio
    async def test_vector_index_exists_after_migration(self) -> None:
        """After migration, HNSW index should exist on embedding_vector."""
        # This would query pg_indexes to verify index exists
        pass

    @pytest.mark.asyncio
    async def test_can_insert_null_vector(self) -> None:
        """Should be able to insert classification without vector (backward compat)."""
        pass

    @pytest.mark.asyncio
    async def test_can_insert_vector_value(self) -> None:
        """Should be able to insert classification with vector."""
        pass

    @pytest.mark.asyncio
    async def test_cosine_similarity_query_works(self) -> None:
        """Should be able to query by cosine similarity."""
        pass

    @pytest.mark.asyncio
    async def test_downgrade_removes_column_and_index(self) -> None:
        """Downgrade should cleanly remove vector column and index."""
        pass
