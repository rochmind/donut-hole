import asyncio
"""Domain ingestion service for importing domains from Pi-hole."""

import logging
from datetime import datetime, timezone
from typing import Optional

import tldextract
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.pihole import PiHoleAPIAdapter
from app.models.domain import Domain

logger = logging.getLogger(__name__)


def extract_root_domain(domain: str) -> str:
    """Extract root domain from full domain."""
    extracted = tldextract.extract(domain)
    return f"{extracted.domain}.{extracted.suffix}"


def _to_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes to UTC for safe comparison."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _pick_later(current: Optional[datetime], candidate: Optional[datetime]) -> Optional[datetime]:
    """Return the later of two datetimes, handling None and naive/aware mixes safely."""
    if not isinstance(candidate, datetime):
        return candidate if current is None or not isinstance(current, datetime) else current
    if not isinstance(current, datetime):
        return candidate
    return candidate if _to_utc(candidate) > _to_utc(current) else current


def _pick_earlier(current: Optional[datetime], candidate: Optional[datetime]) -> Optional[datetime]:
    """Return the earlier of two datetimes, handling None and naive/aware mixes safely."""
    if not isinstance(candidate, datetime):
        return candidate if current is None or not isinstance(current, datetime) else current
    if not isinstance(current, datetime):
        return candidate
    return candidate if _to_utc(candidate) < _to_utc(current) else current


_INGEST_LOCK = asyncio.Lock()


class DomainIngestionService:
    """Service for ingesting domains from Pi-hole."""

    def __init__(self, adapter: Optional[PiHoleAPIAdapter] = None):
        """Initialize the ingestion service."""
        self._custom_adapter = adapter

    def _get_adapters(self) -> list[PiHoleAPIAdapter]:
        from app.config import settings
        if self._custom_adapter is not None:
            return [self._custom_adapter]
        adapters = [PiHoleAPIAdapter(base_url=settings.pihole_url, password=settings.pihole_password)]
        if settings.pihole_url_2:
            adapters.append(
                PiHoleAPIAdapter(
                    base_url=settings.pihole_url_2,
                    password=settings.pihole_password_2 or settings.pihole_password,
                )
            )
        return adapters

    @property
    def adapter(self) -> PiHoleAPIAdapter:
        return self._get_adapters()[0]

    async def ingest_domains(
        self,
        db: AsyncSession,
        from_time: Optional[datetime] = None,
    ) -> dict:
        """Ingest domains from all configured Pi-holes into the database."""
        async with _INGEST_LOCK:
            return await self._ingest_domains_locked(db, from_time=from_time)

    async def _ingest_domains_locked(
        self,
        db: AsyncSession,
        from_time: Optional[datetime] = None,
    ) -> dict:
        """Serialized inner ingestion worker protected by _INGEST_LOCK."""
        logger.info("Starting domain ingestion from Pi-hole(s)")
        pihole_domains = []
        for idx, adp in enumerate(self._get_adapters(), start=1):
            logger.info(f"Fetching domains from Pi-hole #{idx} ({adp.base_url})", extra={"from_time": str(from_time)})
            items = await adp.get_all_domains(from_time=from_time)
            logger.info(f"Pi-hole #{idx} returned {len(items)} domains")
            pihole_domains.extend(items)

        ingested_count = 0
        pending_domains: dict[str, Domain] = {}

        for domain_info in pihole_domains:
            norm_name = (domain_info.domain or "").strip().lower().rstrip(".")
            if not norm_name:
                continue

            pending_domain = pending_domains.get(norm_name)
            if pending_domain is not None:
                pending_domain.last_seen = _pick_later(pending_domain.last_seen, domain_info.last_seen)
                pending_domain.first_seen = _pick_earlier(pending_domain.first_seen, domain_info.first_seen)
                pending_domain.query_count = pending_domain.query_count + domain_info.query_count
                continue

            # Check if domain already exists (case-insensitive)
            result = await db.execute(select(Domain).where(func.lower(Domain.name) == norm_name))
            existing_domain = result.scalar_one_or_none()

            if existing_domain:
                # Update existing domain and cache in pending_domains for Pi-hole #2
                existing_domain.last_seen = _pick_later(existing_domain.last_seen, domain_info.last_seen)
                existing_domain.query_count = existing_domain.query_count + domain_info.query_count
                pending_domains[norm_name] = existing_domain
            else:
                # Create new domain
                new_domain = Domain(
                    name=norm_name,
                    root_domain=extract_root_domain(norm_name),
                    first_seen=domain_info.first_seen,
                    last_seen=domain_info.last_seen,
                    query_count=domain_info.query_count,
                    source="pihole-api",
                )
                db.add(new_domain)
                pending_domains[norm_name] = new_domain
                ingested_count += 1

        await db.commit()
        await refresh_daily_query_stats(db)
        logger.info("Domain ingestion complete", extra={"imported": ingested_count})
        return {"imported": ingested_count}

    async def ingest_device_queries(self, db: AsyncSession) -> int:
        """Ingest device query data from Pi-hole."""
        from app.models.device_queries import DeviceQueries

        ingested_count = 0
        pending_device_queries: dict[tuple, DeviceQueries] = {}
        for idx, adp in enumerate(self._get_adapters(), start=1):
            devices = await adp.get_devices()
            for device in devices:
                device_domains = await adp.get_device_domains(device)

                for device_info in device_domains:
                    # Find the domain in our database
                    result = await db.execute(select(Domain).where(Domain.name == device_info.domain))
                    domain = result.scalar_one_or_none()

                    if not domain:
                        continue

                    pending_key = (domain.id, device_info.device_name)
                    pending_dq = pending_device_queries.get(pending_key)
                    if pending_dq is not None:
                        pending_dq.query_count = pending_dq.query_count + device_info.query_count
                        pending_dq.last_seen = _pick_later(pending_dq.last_seen, device_info.last_seen)
                        continue

                    # Check if device query already exists
                    result = await db.execute(
                        select(DeviceQueries).where(
                            DeviceQueries.domain_id == domain.id,
                            DeviceQueries.device_name == device_info.device_name,
                        )
                    )
                    existing = result.scalar_one_or_none()

                    if existing:
                        existing.query_count = existing.query_count + device_info.query_count
                        existing.last_seen = device_info.last_seen
                    else:
                        device_query = DeviceQueries(
                            domain_id=domain.id,
                            device_name=device_info.device_name,
                            query_count=device_info.query_count,
                            first_seen=device_info.first_seen,
                            last_seen=device_info.last_seen,
                        )
                        db.add(device_query)
                        pending_device_queries[pending_key] = device_query
                        ingested_count += 1
        await db.commit()
        return ingested_count

    async def close(self):
        """Close the adapter."""
        await self.adapter.close()

    async def analyze_pending_domains(self, db: AsyncSession, batch_size: int = 3) -> int:
        """Analyze all unclassified domains using LLM in batches."""
        import asyncio
        import json
        from app.config import settings
        from app.services.classification import normalize_category
        from app.models.classification import Classification
        from app.llm.router import get_llm_router
        from sqlalchemy import select

        logger.info("Starting batch analysis of unclassified domains")

        # Get all domains without classification
        result = await db.execute(
            select(Domain).where(~Domain.id.in_(select(Classification.domain_id)))
        )
        unclassified_domains = result.scalars().all()

        logger.info(f"Found {len(unclassified_domains)} unclassified domains")

        if not unclassified_domains:
            logger.info("No domains to analyze")
            return 0

        analyzed_count = 0

        # Fast-path RFC-reserved .arpa reverse-DNS and single-label local LAN hostnames
        remaining_domains = []
        for domain in unclassified_domains:
            name_lower = domain.name.lower().rstrip(".")
            if name_lower.startswith("_"):
                db.add(
                    Classification(
                        domain_id=domain.id,
                        category="DNS-SD",
                        confidence=100,
                        reasoning="DNS-Based Service Discovery / SRV record (_service).",
                        llm_provider="rule",
                        llm_model="dns-sd-rule",
                    )
                )
                analyzed_count += 1
            elif name_lower.endswith(".arpa") or "." not in name_lower:
                db.add(
                    Classification(
                        domain_id=domain.id,
                        category="Local",
                        confidence=100,
                        reasoning="Local network reverse DNS (.arpa) or internal LAN hostname.",
                        llm_provider="rule",
                        llm_model="local-network-rule",
                    )
                )
                analyzed_count += 1
            else:
                remaining_domains.append(domain)

        if analyzed_count > 0:
            await db.commit()
            logger.info(f"Fast-classified {analyzed_count} local/.arpa domains as Local (100%)")

        unclassified_domains = remaining_domains
        llm_router = get_llm_router()

        # Get configurable delay from settings
        delay_seconds = settings.llm_request_delay_seconds

        # Process in batches - send ALL domains in a batch to the LLM in ONE request
        for i in range(0, len(unclassified_domains), batch_size):
            batch = unclassified_domains[i : i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (len(unclassified_domains) + batch_size - 1) // batch_size
            logger.info(f"Processing batch {batch_num}/{total_batches}: {len(batch)} domains")

            try:
                # Extract domain names
                domain_names = [d.name for d in batch]

                # Send ALL domains to LLM in ONE request
                results = await llm_router.classify_batch(domain_names)

                # Save each classification result directly
                for domain, classification_result in zip(batch, results):
                    try:
                        # Create classification directly
                        classification = Classification(
                            domain_id=domain.id,
                            category=normalize_category(classification_result.category),
                            confidence=classification_result.confidence,
                            reasoning=classification_result.reasoning,
                            llm_provider=classification_result.provider,
                            llm_model=classification_result.model,
                        )

                        # Embedding persistence is intentionally disabled for now.
                        # The database column uses pgvector while this service stores JSON strings.
                        # Keeping this as None avoids write failures during classification.
                        classification.embedding = None

                        db.add(classification)
                        analyzed_count += 1
                        logger.info(f"Analyzed domain: {domain.name}")
                    except Exception as e:
                        logger.error(f"Failed to save classification for {domain.name}: {e}")

                # Commit batch
                await db.commit()

            except Exception as e:
                logger.error(f"Batch classification failed: {e}")
                await db.rollback()

            # Delay between batches to avoid rate limiting
            if i + batch_size < len(unclassified_domains):
                await asyncio.sleep(delay_seconds)

        logger.info(f"Analysis complete. Analyzed {analyzed_count} domains")
        if analyzed_count > 0:
            from app.services.auto_decision import get_auto_decision_service
            auto_count = await get_auto_decision_service().apply_auto_decisions(db)
            logger.info(f"Auto-decisions applied to {auto_count} domains")
        return analyzed_count


async def refresh_daily_query_stats(db: AsyncSession) -> None:
    """Upsert daily_query_stats from domains + classifications and clear timeseries cache."""
    from sqlalchemy import text
    await db.execute(text("""
        INSERT INTO daily_query_stats (day, category, request_count, unique_domains, updated_at)
        SELECT
            DATE(COALESCE(d.last_seen, d.first_seen, d.created_at, NOW())) AS day,
            c.category,
            COALESCE(SUM(d.query_count), 0)::int AS request_count,
            COUNT(DISTINCT d.id)::int AS unique_domains,
            NOW()
        FROM domains d
        JOIN classifications c ON c.domain_id = d.id
        GROUP BY 1, 2
        ON CONFLICT (day, category) DO UPDATE
        SET request_count  = EXCLUDED.request_count,
            unique_domains = EXCLUDED.unique_domains,
            updated_at     = NOW();
    """))
    await db.commit()
    try:
        from app.api.v1.stats import _timeseries_cache
        _timeseries_cache._store.clear()
    except Exception:
        pass
