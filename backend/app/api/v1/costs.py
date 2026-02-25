"""Cost tracking API routes."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.llm_usage import LLMUsage
from app.schemas.cost import CostHistoryResponse

router = APIRouter(prefix="/costs", tags=["costs"])


def _normalize_period(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


@router.get("/history", response_model=CostHistoryResponse)
async def get_cost_history(
    start: Optional[date] = Query(
        None, description="Return records on or after this date (YYYY-MM-DD)"
    ),
    end: Optional[date] = Query(
        None, description="Return records on or before this date (YYYY-MM-DD)"
    ),
    domain_id: Optional[UUID] = Query(None, description="Optional domain filter"),
    db: AsyncSession = Depends(get_db),
):
    """Return aggregated cost history with optional filters."""

    day_expr = func.date(LLMUsage.created_at)
    filters: List[Any] = []
    if start:
        filters.append(day_expr >= start)
    if end:
        filters.append(day_expr <= end)
    if domain_id:
        filters.append(LLMUsage.domain_id == domain_id)

    def apply_filters(query: Any) -> Any:
        return query.where(*filters) if filters else query

    daily_query = (
        select(
            day_expr.label("period"),
            func.sum(LLMUsage.total_cost).label("total_cost"),
        )
        .group_by(day_expr)
        .order_by(day_expr.desc())
    )
    daily_query = apply_filters(daily_query)
    daily_result = await db.execute(daily_query)

    provider_query = (
        select(
            day_expr.label("period"),
            LLMUsage.provider,
            func.sum(LLMUsage.total_cost).label("cost"),
            func.sum(LLMUsage.total_tokens).label("tokens"),
        )
        .group_by(day_expr, LLMUsage.provider)
        .order_by(day_expr.desc(), LLMUsage.provider)
    )
    provider_query = apply_filters(provider_query)
    provider_result = await db.execute(provider_query)

    model_query = (
        select(
            day_expr.label("period"),
            LLMUsage.provider,
            LLMUsage.model,
            func.sum(LLMUsage.total_cost).label("cost"),
            func.sum(LLMUsage.total_tokens).label("tokens"),
        )
        .group_by(day_expr, LLMUsage.provider, LLMUsage.model)
        .order_by(day_expr.desc(), LLMUsage.provider, LLMUsage.model)
    )
    model_query = apply_filters(model_query)
    model_result = await db.execute(model_query)

    items_map: Dict[str, Dict[str, Any]] = {}

    for row in daily_result.all():
        period = _normalize_period(row.period)
        items_map.setdefault(
            period,
            {
                "date": period,
                "total_cost": float(row.total_cost or 0.0),
                "by_provider": [],
                "by_model": [],
            },
        )

    for period_value, provider, cost, tokens in provider_result.all():
        period = _normalize_period(period_value)
        entry = items_map.setdefault(
            period,
            {
                "date": period,
                "total_cost": 0.0,
                "by_provider": [],
                "by_model": [],
            },
        )
        entry["by_provider"].append(
            {
                "provider": provider,
                "cost": float(cost or 0.0),
                "tokens": int(tokens or 0),
            }
        )

    for period_value, provider, model, cost, tokens in model_result.all():
        period = _normalize_period(period_value)
        entry = items_map.setdefault(
            period,
            {
                "date": period,
                "total_cost": 0.0,
                "by_provider": [],
                "by_model": [],
            },
        )
        entry["by_model"].append(
            {
                "provider": provider,
                "model": model,
                "cost": float(cost or 0.0),
                "tokens": int(tokens or 0),
            }
        )

    items = sorted(items_map.values(), key=lambda entry: entry["date"], reverse=True)
    total_cost = sum(entry["total_cost"] for entry in items) if items else 0.0
    period_start = start.isoformat() if start else (items[-1]["date"] if items else None)
    period_end = end.isoformat() if end else (items[0]["date"] if items else None)

    return {
        "items": items,
        "total_cost": float(total_cost),
        "period": {"start": period_start, "end": period_end},
    }
