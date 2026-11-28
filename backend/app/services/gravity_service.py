"""Service powering the Pi-hole gravity blocklist feed."""

from __future__ import annotations

import asyncio
import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from time import perf_counter
from typing import Callable

try:
    import structlog
except ImportError:  # pragma: no cover
    import logging

    class _StructlogShim:
        class Logger:
            def __init__(self) -> None:
                self._logger = logging.getLogger("gravity_service")

            def _log(self, level: int, msg: str, *args, **kwargs) -> None:
                self._logger.log(level, msg, *args)

            def info(self, msg: str, *args, **kwargs) -> None:
                self._log(logging.INFO, msg, *args, **kwargs)

            def error(self, msg: str, *args, **kwargs) -> None:
                self._log(logging.ERROR, msg, *args, **kwargs)

            def debug(self, msg: str, *args, **kwargs) -> None:
                self._log(logging.DEBUG, msg, *args, **kwargs)

            def exception(self, msg: str, *args, **kwargs) -> None:
                self._log(logging.ERROR, msg, *args, **kwargs)

        def get_logger(self) -> "_StructlogShim.Logger":
            return self.Logger()

    structlog = _StructlogShim()
from prometheus_client import Counter, Gauge, Histogram
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.decision import Decision
from app.models.domain import Domain

logger = structlog.get_logger()

GRAVITY_GENERATIONS = Counter(
    "gravity_generations_total",
    "Total gravity snapshot generations",
    ["status"],
)

GRAVITY_DURATION = Histogram(
    "gravity_generation_duration_seconds",
    "Time to generate gravity snapshot",
)

GRAVITY_CACHE_HITS = Counter(
    "gravity_cache_hits_total",
    "Total gravity cache hits",
)

GRAVITY_CACHE_MISSES = Counter(
    "gravity_cache_misses_total",
    "Total gravity cache misses",
)

GRAVITY_DOMAIN_COUNT = Gauge(
    "gravity_domain_count",
    "Number of domains in current gravity snapshot",
)

GRAVITY_SNAPSHOT_AGE = Gauge(
    "gravity_snapshot_age_seconds",
    "Age of current gravity snapshot in seconds",
)


@dataclass(frozen=True)
class GravitySnapshot:
    """Immutable snapshot representing a gravity output."""

    generated_at: datetime
    domains: tuple[str, ...]
    domain_count: int
    snapshot_hash: str

    @property
    def age_seconds(self) -> int:
        return int((datetime.utcnow() - self.generated_at).total_seconds())


class GravityServiceError(Exception):
    """Base exception for gravity service failures."""


class GravityServiceStaleError(GravityServiceError):
    """Raised when no usable snapshot is available."""


class GravityServiceProcessingError(GravityServiceError):
    """Raised when data normalization fails."""


def canonicalize_domain(domain: str) -> str:
    """Normalize domain: lowercase ASCII, strip trailing dots, convert IDN to punycode."""
    domain = domain.strip().lower().rstrip(".")
    if not domain:
        return ""

    if not domain.isascii():
        domain = domain.encode("idna").decode("ascii")

    return domain


class GravityService:
    """Cache-backed gravity snapshot generator with safeties."""

    BASE_TTL_SECONDS = 60  # 1 minute
    JITTER_FACTOR = 0.1
    MAX_STALE_SECONDS = 4 * 60 * 60
    NEGATIVE_CACHE_SECONDS = 30

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] | None = None,
        ttl_supplier: Callable[[], timedelta] | None = None,
        max_stale_seconds: int | None = None,
        negative_cache_seconds: int | None = None,
    ) -> None:
        self._snapshot: GravitySnapshot | None = None
        self._expires_at: datetime | None = None
        self._negative_cache_until: datetime | None = None
        self._lock = asyncio.Lock()
        self._clock = clock or datetime.utcnow
        self._ttl_supplier = ttl_supplier
        self._max_stale_seconds = max_stale_seconds or self.MAX_STALE_SECONDS
        self._negative_cache_seconds = negative_cache_seconds or self.NEGATIVE_CACHE_SECONDS

    async def get_snapshot(self, db: AsyncSession) -> GravitySnapshot:
        now = self._clock()
        if self._is_cache_valid(now):
            assert self._snapshot
            return self._record_cache_hit(self._snapshot)

        if self._negative_cache_until and now < self._negative_cache_until:
            return self._serve_stale_or_raise(now)

        async with self._lock:
            now = self._clock()
            if self._is_cache_valid(now):
                assert self._snapshot
                return self._record_cache_hit(self._snapshot)

            if self._negative_cache_until and now < self._negative_cache_until:
                return self._serve_stale_or_raise(now)

            GRAVITY_CACHE_MISSES.inc()
            start = perf_counter()
            try:
                snapshot = await self._regenerate(db)
            except Exception as exc:  # pylint: disable=broad-except
                duration = perf_counter() - start
                GRAVITY_DURATION.observe(duration)
                GRAVITY_GENERATIONS.labels(status="failure").inc()
                logger.error(
                    "gravity_regeneration_failed",
                    event_id="gravity.reg.fail",
                    error=str(exc),
                    error_type=type(exc).__name__,
                    serving_stale=True,
                )
                self._negative_cache_until = self._clock() + timedelta(
                    seconds=self._negative_cache_seconds
                )
                if self._snapshot:
                    return self._serve_stale_or_raise(self._clock())

                raise GravityServiceStaleError("Gravity feed is temporarily unavailable") from exc

            duration = perf_counter() - start
            GRAVITY_DURATION.observe(duration)
            GRAVITY_GENERATIONS.labels(status="success").inc()
            duration_ms = int(duration * 1000)

            self._snapshot = snapshot
            ttl = self._compute_ttl()
            self._expires_at = snapshot.generated_at + ttl
            self._negative_cache_until = None
            GRAVITY_DOMAIN_COUNT.set(snapshot.domain_count)
            GRAVITY_SNAPSHOT_AGE.set(snapshot.age_seconds)
            logger.info(
                "gravity_snapshot_generated",
                event_id="gravity.gen",
                domain_count=snapshot.domain_count,
                generation_duration_ms=duration_ms,
                cache_hit=False,
            )
            logger.debug(
                "Gravity snapshot refreshed with %d domains (TTL=%s)",
                snapshot.domain_count,
                ttl,
            )
            return snapshot

    def invalidate(self) -> None:
        self._snapshot = None
        self._expires_at = None

    def _is_cache_valid(self, now: datetime) -> bool:
        return bool(self._snapshot and self._expires_at and now < self._expires_at)

    def _record_cache_hit(self, snapshot: GravitySnapshot) -> GravitySnapshot:
        GRAVITY_CACHE_HITS.inc()
        age = snapshot.age_seconds
        GRAVITY_DOMAIN_COUNT.set(snapshot.domain_count)
        GRAVITY_SNAPSHOT_AGE.set(age)
        logger.info(
            "gravity_cache_hit",
            event_id="gravity.cache.hit",
            age_seconds=age,
            domain_count=snapshot.domain_count,
        )
        return snapshot

    def _serve_stale_or_raise(self, now: datetime) -> GravitySnapshot:
        if not self._snapshot:
            raise GravityServiceStaleError("No gravity snapshot available")

        age = (now - self._snapshot.generated_at).total_seconds()
        GRAVITY_DOMAIN_COUNT.set(self._snapshot.domain_count)
        GRAVITY_SNAPSHOT_AGE.set(age)
        if age > self._max_stale_seconds:
            raise GravityServiceStaleError("Gravity snapshot stale beyond max age")

        return self._snapshot

    async def _regenerate(self, db: AsyncSession) -> GravitySnapshot:
        query = select(Domain.name).join(Decision).where(Decision.action == "block")
        result = await db.execute(query)
        raw_domains = result.scalars().all()

        canonical_domains: set[str] = set()
        for raw in raw_domains:
            if not isinstance(raw, str):
                continue
            try:
                canonical = canonicalize_domain(raw)
            except Exception as exc:
                logger.exception("Failed to canonicalize domain %r", raw)
                raise GravityServiceProcessingError("Domain canonicalization failed") from exc

            if canonical:
                canonical_domains.add(canonical)

        ordered_domains = tuple(sorted(canonical_domains))
        payload = "\n".join(ordered_domains).encode("utf-8")
        snapshot_hash = hashlib.sha256(payload).hexdigest()

        return GravitySnapshot(
            generated_at=self._clock(),
            domains=ordered_domains,
            domain_count=len(ordered_domains),
            snapshot_hash=snapshot_hash,
        )

    def _compute_ttl(self) -> timedelta:
        if self._ttl_supplier:
            return self._ttl_supplier()

        jitter = random.uniform(1.0 - self.JITTER_FACTOR, 1.0 + self.JITTER_FACTOR)
        ttl_seconds = max(1, int(self.BASE_TTL_SECONDS * jitter))
        return timedelta(seconds=ttl_seconds)


_gravity_service: GravityService | None = None


def get_gravity_service() -> GravityService:
    """Return a singleton gravity service instance."""
    global _gravity_service
    if _gravity_service is None:
        _gravity_service = GravityService()
    return _gravity_service
