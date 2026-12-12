import os
"""Main FastAPI application."""

import logging
from contextlib import asynccontextmanager
from typing import Sequence, cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.services.app_settings import load_persisted_settings
from app.api import public
from app.api.v1 import (
    auth,
    config,
    costs,
    decisions,
    domains,
    export,
    gravity_health,
    stats,
    usage,
)
from app.services.scheduler import get_scheduler

# Configure logging
# 1. Configure logging FIRST before importing local modules
log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    force=True,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    await init_db()

    try:
        async with AsyncSessionLocal() as db:
            await load_persisted_settings(db)
    except Exception as e:
        logging.getLogger(__name__).warning(f"Failed to load persisted settings: {e}")

    # Start scheduler
    try:
        scheduler = get_scheduler()
        scheduler.start()
    except Exception as e:
        print(f"Warning: Failed to start scheduler: {e}")

    yield

    # Shutdown
    try:
        scheduler = get_scheduler()
        scheduler.shutdown()
    except Exception as e:
        print(f"Warning: Failed to shutdown scheduler: {e}")


app = FastAPI(
    title="Donut-Hole API",
    description="AI-enhanced Pi-hole domain classifier with vector-based learning",
    version=os.getenv("BACKEND_VERSION", "1.0.1"),
    lifespan=lifespan,
    telemetry=False,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=cast(Sequence[str], settings.cors_origins or []),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(domains.router, prefix=settings.api_v1_prefix)
app.include_router(stats.router, prefix=settings.api_v1_prefix)
app.include_router(export.router, prefix=settings.api_v1_prefix)
app.include_router(decisions.router, prefix=settings.api_v1_prefix)
app.include_router(config.router, prefix=settings.api_v1_prefix)
app.include_router(usage.router, prefix=settings.api_v1_prefix)
app.include_router(costs.router, prefix=settings.api_v1_prefix)
app.include_router(gravity_health.router, prefix=settings.api_v1_prefix)
app.include_router(public.router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Donut-Hole API", "version": os.getenv("BACKEND_VERSION", "1.0.1")}
