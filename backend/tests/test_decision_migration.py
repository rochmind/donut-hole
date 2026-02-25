"""Integration tests for decision action migration (007)."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine


CHECK_CONSTRAINT_SQL = """
    ALTER TABLE decisions
    ADD CONSTRAINT chk_decision_action
    CHECK (action IN ('block', 'allow', 'unknown'))
"""

INDEX_SQL = """
    CREATE INDEX ix_decisions_action ON decisions (action)
"""

DROP_INDEX_SQL = """
    DROP INDEX IF EXISTS ix_decisions_action
"""

DROP_CONSTRAINT_SQL = """
    ALTER TABLE decisions
    DROP CONSTRAINT IF EXISTS chk_decision_action
"""

CREATE_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS decisions (
        id uuid PRIMARY KEY,
        domain_id uuid NOT NULL UNIQUE,
        action varchar(20) NOT NULL,
        decided_at timestamptz NOT NULL DEFAULT now()
    )
"""

DROP_TABLE_SQL = """
    DROP TABLE IF EXISTS decisions
"""


async def apply_upgrade(conn: AsyncConnection) -> None:
    await conn.execute(text(CHECK_CONSTRAINT_SQL))
    await conn.execute(text(INDEX_SQL))


async def apply_downgrade(conn: AsyncConnection) -> None:
    await conn.execute(text(DROP_INDEX_SQL))
    await conn.execute(text(DROP_CONSTRAINT_SQL))


async def constraint_exists(conn: AsyncConnection) -> bool:
    result = await conn.execute(
        text(
            """
            SELECT constraint_name
            FROM information_schema.table_constraints
            WHERE table_name = 'decisions'
              AND constraint_name = 'chk_decision_action'
            """
        )
    )
    return result.scalar_one_or_none() is not None


async def index_exists(conn: AsyncConnection) -> bool:
    result = await conn.execute(
        text(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'decisions'
              AND indexname = 'ix_decisions_action'
            """
        )
    )
    return result.scalar_one_or_none() is not None


@pytest.fixture(scope="session")
async def pg_engine() -> AsyncGenerator[AsyncEngine, None]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("PostgreSQL migration tests require TEST_DATABASE_URL")
    engine = create_async_engine(url, future=True)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def decisions_table(pg_engine: AsyncEngine) -> AsyncGenerator[None, None]:
    async with pg_engine.begin() as conn:
        await conn.execute(text(DROP_TABLE_SQL))
        await conn.execute(text(CREATE_TABLE_SQL))
    try:
        yield
    finally:
        async with pg_engine.begin() as conn:
            await conn.execute(text(DROP_TABLE_SQL))


@pytest.mark.integration
async def test_upgrade_adds_constraint_and_index(pg_engine: AsyncEngine, decisions_table) -> None:
    async with pg_engine.begin() as conn:
        await apply_upgrade(conn)
        assert await constraint_exists(conn)
        assert await index_exists(conn)
        await apply_downgrade(conn)


@pytest.mark.integration
async def test_downgrade_removes_constraint_and_index(
    pg_engine: AsyncEngine, decisions_table
) -> None:
    async with pg_engine.begin() as conn:
        await apply_upgrade(conn)
        await apply_downgrade(conn)
        assert not await constraint_exists(conn)
        assert not await index_exists(conn)


@pytest.mark.integration
async def test_invalid_action_insert_raises(pg_engine: AsyncEngine, decisions_table) -> None:
    async with pg_engine.connect() as conn:
        transaction = await conn.begin()
        try:
            await apply_upgrade(conn)
            with pytest.raises(IntegrityError):
                await conn.execute(
                    text(
                        """
                        INSERT INTO decisions (id, domain_id, action, decided_at)
                        VALUES (:id, :domain_id, :action, :decided_at)
                        """
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "domain_id": str(uuid.uuid4()),
                        "action": "malformed",
                        "decided_at": datetime.now(timezone.utc),
                    },
                )
        finally:
            await transaction.rollback()
    async with pg_engine.begin() as conn:
        await apply_downgrade(conn)
