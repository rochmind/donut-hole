"""Test configuration and fixtures for Donut-Hole backend."""

import asyncio
from datetime import datetime
from typing import AsyncGenerator, Generator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.main import app
from app.models.base import Base
from app.database import get_db


@pytest.fixture(scope="function", autouse=True)
def reset_gravity_cache():
    """Reset gravity service cache before each test."""
    import app.api.public as public_api
    import app.services.gravity_service as gravity_module

    gravity_module._gravity_service = None
    public_api._gravity_service = gravity_module.get_gravity_service()
    yield
    gravity_module._gravity_service = None
    public_api._gravity_service = gravity_module.get_gravity_service()


@pytest.fixture(scope="function", autouse=True)
def reset_timeseries_cache():
    """Reset timeseries cache before each test."""
    import app.api.v1.stats as stats_api

    stats_api.set_timeseries_clock(datetime.utcnow)
    yield
    stats_api.set_timeseries_clock(datetime.utcnow)


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Create test engine at module level - tables created once per session
test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    echo=False,
)


@pytest.fixture(scope="session", autouse=True)
async def setup_database():
    """Create all tables once for the test session."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await test_engine.dispose()


# Current test session for dependency override (set by test_db fixture)
_current_test_session: AsyncSession | None = None


async def override_get_db():
    """Override get_db to use the current test database session."""
    global _current_test_session
    if _current_test_session is not None:
        yield _current_test_session
    else:
        # Fallback to a new session if no test session is active
        async_session = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
        async with async_session() as session:
            yield session


# Override the dependency
app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
async def test_db() -> AsyncGenerator[AsyncSession, None]:
    """Provide a test database session with automatic cleanup."""
    global _current_test_session
    async_session = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        _current_test_session = session
        yield session
        # Clean up: delete all data from tables
        from sqlalchemy import text

        async with test_engine.begin() as conn:
            # Delete in order to respect foreign keys
            await conn.execute(text("DELETE FROM decisions"))
            await conn.execute(text("DELETE FROM domains"))
            await conn.execute(text("DELETE FROM device_queries"))
            await conn.execute(text("DELETE FROM query_timelines"))
            await conn.execute(text("DELETE FROM classifications"))
        _current_test_session = None


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create a test client for the FastAPI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def sample_domain() -> dict:
    """Sample domain data for testing."""
    return {
        "name": "ads.example.com",
        "root_domain": "example.com",
        "first_seen": "2024-01-01T00:00:00Z",
        "last_seen": "2024-01-01T00:00:00Z",
        "query_count": 100,
        "query_trend": "stable",
        "source": "pihole-api",
    }


@pytest.fixture
def sample_classification() -> dict:
    """Sample classification data for testing."""
    return {
        "category": "AD_TRACKING",
        "confidence": 85,
        "reasoning": "This domain serves advertising content",
        "llm_provider": "openai",
        "llm_model": "gpt-4",
    }
