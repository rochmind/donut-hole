"""Scheduler service for background tasks."""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import Date, delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.services.ingestion import DomainIngestionService
from app.services.export_service import get_export_service
from app.models.daily_query_stats import DailyQueryStats
from app.models.domain import Domain
from app.models.classification import Classification
from app.models.device_queries import DeviceQueries
from app.models.scheduled_export import ScheduledExport

logger = logging.getLogger(__name__)


class SchedulerService:
    """Service for managing scheduled background tasks."""

    def __init__(self):
        """Initialize the scheduler."""
        self.scheduler = AsyncIOScheduler()
        self.ingestion_service = DomainIngestionService()

    async def ingest_domains_job(self):
        """Job to ingest domains from Pi-hole and auto-classify."""
        from app.services.app_settings import is_polling_paused
        if is_polling_paused():
            logger.info("Skipping scheduled domain ingestion (polling is paused in Settings)")
            return
        logger.info("Starting domain ingestion job")
        async with AsyncSessionLocal() as db:
            try:
                result = await self.ingestion_service.ingest_domains(db)
                count = result.get("imported", 0) if isinstance(result, dict) else result
                logger.info("Ingested domains via scheduler", extra={"imported": count})

                # Auto-classify newly ingested domains
                if count > 0:
                    analyzed = await self.ingestion_service.analyze_pending_domains(db)
                    logger.info(f"Auto-classified {analyzed} domains")
            except Exception as e:
                logger.error(f"Error during domain ingestion: {e}")

    async def ingest_device_queries_job(self):
        """Job to ingest device queries from Pi-hole."""
        logger.info("Starting device queries ingestion job")
        async with AsyncSessionLocal() as db:
            try:
                count = await self.ingestion_service.ingest_device_queries(db)
                logger.info(f"Ingested {count} device queries")
            except Exception as e:
                logger.error(f"Error during device queries ingestion: {e}")

    async def run_scheduled_export_job(self, export_id: uuid.UUID):
        """Job to run a scheduled export."""
        logger.info(f"Starting scheduled export job for {export_id}")
        async with AsyncSessionLocal() as db:
            try:
                # Get the scheduled export config
                result = await db.execute(
                    select(ScheduledExport).where(ScheduledExport.id == export_id)
                )
                scheduled = result.scalar_one_or_none()

                if not scheduled or not scheduled.is_active:
                    logger.info(f"Scheduled export {export_id} not found or inactive")
                    return

                # Generate export
                export_service = get_export_service()
                domains = await export_service.generate_hosts_export(db, action="block")

                # Write export file
                filepath = await export_service.write_export_file(
                    domains, scheduled.format, export_id
                )

                # Update last run info
                scheduled.last_run = datetime.utcnow()
                scheduled.last_domain_count = len(domains)
                await db.commit()

                logger.info(f"Scheduled export {export_id} completed: {len(domains)} domains")
            except Exception as e:
                logger.error(f"Error during scheduled export: {e}")

    async def daily_query_stats_job(self):
        """Job to refresh daily query aggregates from domains + classifications."""
        from app.services.ingestion import refresh_daily_query_stats
        logger.info("Starting daily query stats aggregation", extra={"job": "daily_query_stats"})
        async with AsyncSessionLocal() as db:
            try:
                await refresh_daily_query_stats(db)
                logger.info("Daily query stats aggregation complete")
            except Exception as exc:
                logger.error(
                    "Error during daily query stats aggregation",
                    extra={"error": str(exc)},
                )

    async def _aggregate_daily_query_stats(self, db: AsyncSession) -> int:
        lookback_days = settings.timeseries_lookback_days
        now = datetime.utcnow()
        cutoff = now - timedelta(days=lookback_days)
        start_date = cutoff.date()

        day_bucket = func.date_trunc("day", func.timezone("UTC", DeviceQueries.first_seen)).cast(
            Date
        )
        query = (
            select(
                day_bucket.label("day"),
                Classification.category,
                func.sum(DeviceQueries.query_count).label("request_count"),
                func.count(func.distinct(DeviceQueries.domain_id)).label("unique_domains"),
            )
            .join(Domain, DeviceQueries.domain_id == Domain.id)
            .join(Classification, Domain.id == Classification.domain_id)
            .where(DeviceQueries.first_seen >= cutoff)
            .group_by(day_bucket, Classification.category)
            .order_by(day_bucket, Classification.category)
        )
        result = await db.execute(query)
        rows = result.mappings().all()

        await db.execute(delete(DailyQueryStats).where(DailyQueryStats.day < start_date))

        if not rows:
            await db.commit()
            return 0

        for row in rows:
            insert_stmt = pg_insert(DailyQueryStats).values(
                day=row["day"],
                category=row["category"],
                request_count=row["request_count"],
                unique_domains=row["unique_domains"],
            )
            stmt = insert_stmt.on_conflict_do_update(
                index_elements=["day", "category"],
                set_={
                    "request_count": insert_stmt.excluded.request_count,
                    "unique_domains": insert_stmt.excluded.unique_domains,
                    "updated_at": func.now(),
                },
            )
            await db.execute(stmt)

        await db.commit()
        return len(rows)

    def _load_scheduled_exports(self):
        """Load and schedule all active scheduled exports."""
        # This is a simplified version - in production you'd query the DB
        # and schedule each active export based on its cron expression
        pass

    def start(self):
        """Start the scheduler with configured jobs."""
        # Schedule domain ingestion every 5 minutes
        self.scheduler.add_job(
            self.ingest_domains_job,
            "interval",
            minutes=settings.pihole_poll_interval // 60 or 5,
            id="domain_ingestion",
            name="Domain Ingestion",
        )

        # Schedule device queries ingestion every 10 minutes
        self.scheduler.add_job(
            self.ingest_device_queries_job,
            "interval",
            minutes=60,
            id="device_queries_ingestion",
            name="Device Queries Ingestion",
        )

        # Schedule daily aggregation for time-series stats
        self.scheduler.add_job(
            self.daily_query_stats_job,
            "cron",
            hour=1,
            minute=0,
            id="daily_query_stats",
            name="Daily Query Stats Aggregation",
        )

        self.scheduler.start()
        logger.info("Scheduler started")

    def shutdown(self):
        """Shutdown the scheduler."""
        self.scheduler.shutdown()
        logger.info("Scheduler stopped")


# Global scheduler instance
scheduler: Optional[SchedulerService] = None


def get_scheduler() -> SchedulerService:
    """Get the global scheduler instance."""
    global scheduler
    if scheduler is None:
        scheduler = SchedulerService()
    return scheduler
