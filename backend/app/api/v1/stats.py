"""Stats API routes."""

from datetime import datetime, timedelta
from typing import Any, Callable, Optional
import random

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.classification import Classification
from app.models.daily_query_stats import DailyQueryStats
from app.models.decision import Decision
from app.models.device_queries import DeviceQueries
from app.models.domain import Domain
from app.models.query_timeline import QueryTimeline
from app.schemas.stats import StatsResponse, TopDevice

router = APIRouter(prefix="/stats", tags=["stats"])

_TIMESERIES_TTL_SECONDS = 3600  # 1 hour


class TimeseriesCache:
    """Simple per-key cache with deterministic clock control."""

    def __init__(self, ttl_seconds: int, clock: Callable[[], datetime]):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._store: dict[str, dict[str, Any]] = {}

    def get(self, key: str) -> Optional[dict[str, Any]]:
        now = self.clock()
        entry = self._store.get(key)
        if entry and entry["expires_at"] > now:
            return entry["value"]
        if entry:
            self._store.pop(key, None)
        return None

    def set(self, key: str, value: dict[str, Any]) -> None:
        now = self.clock()
        ttl_with_jitter = self.ttl_seconds * (0.9 + 0.2 * random.random())
        self._store[key] = {
            "value": value,
            "expires_at": now + timedelta(seconds=ttl_with_jitter),
        }

    def set_clock(self, clock: Callable[[], datetime]) -> None:
        self.clock = clock
        self._store.clear()


_timeseries_cache = TimeseriesCache(_TIMESERIES_TTL_SECONDS, datetime.utcnow)


def set_timeseries_clock(clock: Callable[[], datetime]) -> None:
    """Swap the clock used by the timeseries cache (for testing)."""
    _timeseries_cache.set_clock(clock)


@router.get("", response_model=StatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get statistics about domains, classifications, and decisions."""
    # Total domains
    total_domains = await db.scalar(select(func.count(Domain.id))) or 0

    # Pending review (domains without decision)
    pending_review = (
        await db.scalar(
            select(func.count(Domain.id)).where(~Domain.id.in_(select(Decision.domain_id)))
        )
        or 0
    )

    # Pending analysis (domains without classification)
    pending_analysis = (
        await db.scalar(
            select(func.count(Domain.id)).where(~Domain.id.in_(select(Classification.domain_id)))
        )
        or 0
    )

    # By category
    category_query = select(Classification.category, func.count().label("category_count")).group_by(
        Classification.category
    )
    category_result = await db.execute(category_query)
    by_category: dict[str, int] = {}
    for category, count in category_result:
        by_category[category] = int(count or 0)

    # By decision
    decision_query = select(Decision.action, func.count().label("decision_count")).group_by(
        Decision.action
    )
    decision_result = await db.execute(decision_query)
    by_decision: dict[str, int] = {}
    for action, count in decision_result:
        by_decision[action] = int(count or 0)

    # Top devices
    device_query = (
        select(
            DeviceQueries.device_name,
            func.sum(DeviceQueries.query_count).label("query_count"),
            func.count(func.distinct(DeviceQueries.domain_id)).label("unique_domains"),
        )
        .group_by(DeviceQueries.device_name)
        .order_by(func.sum(DeviceQueries.query_count).desc())
        .limit(10)
    )
    device_result = await db.execute(device_query)
    top_devices = [
        TopDevice(
            device_name=row.device_name,
            query_count=row.query_count or 0,
            unique_domains=row.unique_domains or 0,
        )
        for row in device_result
    ]

    return StatsResponse(
        total_domains=total_domains,
        pending_review=pending_review,
        pending_analysis=pending_analysis,
        by_category=by_category,
        by_decision=by_decision,
        top_devices=top_devices,
    )


@router.get("/summary", response_model=dict)
async def get_stats_summary(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get stats summary."""
    total_domains = await db.scalar(select(func.count(Domain.id))) or 0
    pending = (
        await db.scalar(
            select(func.count(Domain.id)).where(~Domain.id.in_(select(Decision.domain_id)))
        )
        or 0
    )

    return {
        "total_domains": total_domains,
        "pending_review": pending,
    }


@router.get("/by-category", response_model=dict)
async def get_stats_by_category(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get stats grouped by category."""
    query = select(Classification.category, func.count().label("category_count")).group_by(
        Classification.category
    )
    result = await db.execute(query)

    items = [
        {"category": row["category"], "count": int(row["category_count"] or 0)}
        for row in result.mappings()
    ]

    return {"items": items}


@router.get("/by-decision", response_model=dict)
async def get_stats_by_decision(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get stats grouped by decision action."""
    query = select(Decision.action, func.count().label("count")).group_by(Decision.action)
    result = await db.execute(query)

    items = [{"action": row.action, "count": row.count} for row in result]

    return {"items": items}


@router.get("/by-device", response_model=dict)
async def get_stats_by_device(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get stats grouped by device."""
    query = (
        select(
            DeviceQueries.device_name,
            func.sum(DeviceQueries.query_count).label("query_count"),
            func.count(func.distinct(DeviceQueries.domain_id)).label("unique_domains"),
        )
        .group_by(DeviceQueries.device_name)
        .order_by(func.sum(DeviceQueries.query_count).desc())
    )
    result = await db.execute(query)

    items = [
        {
            "device_name": row.device_name,
            "query_count": row.query_count or 0,
            "unique_domains": row.unique_domains or 0,
        }
        for row in result
    ]

    return {"items": items}


@router.get("/timeline", response_model=dict)
async def get_stats_timeline(
    period: str = Query("day", description="Period: day, week, month"),
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get stats timeline."""
    if period not in ["day", "week", "month"]:
        period = "day"

    # For now, return empty timeline
    return {"items": [], "period": period}


@router.get("/timeseries", response_model=dict)
async def get_category_timeseries(
    period: str = Query("week", description="Period: day, week, month"),
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get exact per-day request counts grouped by category."""

    period = _normalize_period(period)
    return await get_timeseries_cached(period, category, db)


def _normalize_period(period: str) -> str:
    return period if period in {"day", "week", "month"} else "week"


async def get_timeseries_cached(period: str, category: Optional[str], db: AsyncSession):
    cache_key = f"{period}:{category or 'all'}"
    cached = _timeseries_cache.get(cache_key)
    if cached:
        return cached

    data = await _get_timeseries_data(period, category, db)
    _timeseries_cache.set(cache_key, data)
    return data


async def _get_timeseries_data(period: str, category: Optional[str], db: AsyncSession):
    stats_payload = await _fetch_timeseries_from_daily_stats(period, category, db)
    if stats_payload and stats_payload["items"]:
        return stats_payload
    return await _generate_timeseries(period, category, db)


async def _fetch_timeseries_from_daily_stats(
    period: str, category: Optional[str], db: AsyncSession
):
    start_date = _period_start_date(period)
    query = (
        select(
            DailyQueryStats.day,
            DailyQueryStats.category,
            DailyQueryStats.request_count,
        )
        .where(DailyQueryStats.day >= start_date)
        .order_by(DailyQueryStats.day, DailyQueryStats.category)
    )
    if category:
        query = query.where(DailyQueryStats.category == category)

    result = await db.execute(query)
    rows = result.mappings().all()
    if not rows:
        return None

    items = [
        {
            "date": row["day"].isoformat() if hasattr(row["day"], "isoformat") else str(row["day"]),
            "category": row["category"],
            "request_count": row["request_count"] or 0,
        }
        for row in rows
    ]

    return _build_timeseries_payload(items, period, datetime.utcnow())


def _period_start_date(period: str):
    days_map = {"day": 1, "week": 7, "month": 30}
    days = days_map.get(period, 7)
    return (datetime.utcnow() - timedelta(days=days)).date()


def _build_timeseries_payload(
    items: list[dict[str, Any]], period: str, generated_at: datetime
) -> dict[str, Any]:
    day_count = len({item["date"] for item in items})
    category_count = len({item["category"] for item in items})
    return {
        "items": items,
        "period": period,
        "generated_at": generated_at.isoformat(),
        "day_count": day_count,
        "category_count": category_count,
    }


async def _generate_timeseries(period: str, category: Optional[str], db: AsyncSession):
    now = datetime.utcnow()
    if period == "day":
        start_date = now - timedelta(days=1)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=7)

    day_expr = func.date(func.coalesce(Domain.last_seen, Domain.first_seen, Domain.created_at))
    query = (
        select(
            day_expr.label("date"),
            Classification.category,
            func.sum(Domain.query_count).label("request_count"),
        )
        .select_from(Domain)
        .join(Classification, Domain.id == Classification.domain_id)
        .where(func.coalesce(Domain.last_seen, Domain.first_seen, Domain.created_at) >= start_date)
        .group_by(func.date(func.coalesce(Domain.last_seen, Domain.first_seen, Domain.created_at)), Classification.category)
        .order_by(func.date(func.coalesce(Domain.last_seen, Domain.first_seen, Domain.created_at)), Classification.category)
    )

    if category:
        query = query.where(Classification.category == category)

    result = await db.execute(query)
    rows = result.all()

    items = [
        {
            "date": str(row.date),
            "category": row.category,
            "request_count": row.request_count or 0,
        }
        for row in rows
    ]

    return _build_timeseries_payload(items, period, now)


@router.get("/decision-sources", response_model=dict)
async def get_decision_sources(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Return counts of Auto-AI vs Manual decisions."""
    from sqlalchemy import and_, case, or_
    from app.models.auto_decision_rule import AutoDecisionRule

    is_auto = and_(
        AutoDecisionRule.id.isnot(None),
        Classification.confidence >= AutoDecisionRule.min_confidence,
        or_(
            and_(Decision.action == "block", AutoDecisionRule.action == "block"),
            and_(Decision.action.in_(["allow", "approve"]), AutoDecisionRule.action == "approve"),
        ),
    )

    stmt = (
        select(
            Decision.action,
            case((is_auto, "auto"), else_="manual").label("source"),
            func.count(func.distinct(Decision.domain_id)).label("cnt"),
        )
        .select_from(Decision)
        .outerjoin(Classification, Classification.domain_id == Decision.domain_id)
        .outerjoin(
            AutoDecisionRule,
            and_(
                AutoDecisionRule.category == Classification.category,
                AutoDecisionRule.is_active == True,
            ),
        )
        .group_by(Decision.action, "source")
    )

    res = await db.execute(stmt)
    counts = {
        "auto_allow": 0,
        "auto_block": 0,
        "manual_allow": 0,
        "manual_block": 0,
    }
    for action, source, cnt in res:
        act = "allow" if action in ("allow", "approve") else "block"
        counts[f"{source}_{act}"] += int(cnt or 0)

    counts["auto_total"] = counts["auto_allow"] + counts["auto_block"]
    counts["manual_total"] = counts["manual_allow"] + counts["manual_block"]
    return counts
