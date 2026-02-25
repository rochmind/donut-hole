"""LLM Usage API endpoints."""

from typing import Optional

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.database import get_db
from app.models.llm_usage import LLMUsage

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("")
async def get_usage(
    provider: Optional[str] = Query(None, description="Filter by provider"),
    model: Optional[str] = Query(None, description="Filter by model"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """Get LLM usage history with optional filters."""
    async for db in get_db():
        query = select(LLMUsage)

        if provider:
            query = query.where(LLMUsage.provider == provider)
        if model:
            query = query.where(LLMUsage.model == model)

        # Get total count
        count_query = select(func.count()).select_from(LLMUsage)
        if provider:
            count_query = count_query.where(LLMUsage.provider == provider)
        if model:
            count_query = count_query.where(LLMUsage.model == model)

        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        # Get paginated results
        query = query.order_by(LLMUsage.created_at.desc())
        query = query.offset(offset).limit(limit)

        results = await db.execute(query)
        usages = results.scalars().all()

        items = [
            {
                "id": str(u.id),
                "provider": u.provider,
                "model": u.model,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "total_tokens": u.total_tokens,
                "input_cost": u.input_cost,
                "output_cost": u.output_cost,
                "total_cost": u.total_cost,
                "domain_count": u.domain_count if u.domain_count is not None else 1,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in usages
        ]

        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@router.get("/summary")
async def get_usage_summary():
    """Get usage summary totals."""
    async for db in get_db():
        # Total cost
        cost_query = select(func.sum(LLMUsage.total_cost))
        cost_result = await db.execute(cost_query)
        total_cost = cost_result.scalar() or 0.0

        # Total tokens
        tokens_query = select(func.sum(LLMUsage.total_tokens))
        tokens_result = await db.execute(tokens_query)
        total_tokens = tokens_result.scalar() or 0

        # Count
        count_query = select(func.count(LLMUsage.id))
        count_result = await db.execute(count_query)
        total_requests = count_result.scalar() or 0

        # By provider
        provider_query = select(
            LLMUsage.provider,
            func.sum(LLMUsage.total_cost).label("cost"),
            func.sum(LLMUsage.total_tokens).label("tokens"),
            func.count(LLMUsage.id).label("count"),
        ).group_by(LLMUsage.provider)
        provider_result = await db.execute(provider_query)
        by_provider = [
            {"provider": r[0], "cost": r[1] or 0, "tokens": r[2] or 0, "count": r[3]}
            for r in provider_result.all()
        ]

        # By model
        model_query = select(
            LLMUsage.model,
            LLMUsage.provider,
            func.sum(LLMUsage.total_cost).label("cost"),
            func.sum(LLMUsage.total_tokens).label("tokens"),
            func.count(LLMUsage.id).label("count"),
        ).group_by(LLMUsage.model, LLMUsage.provider)
        model_result = await db.execute(model_query)
        by_model = [
            {
                "model": r[0],
                "provider": r[1],
                "cost": r[2] or 0,
                "tokens": r[3] or 0,
                "count": r[4],
            }
            for r in model_result.all()
        ]

        return {
            "total_cost": total_cost,
            "total_tokens": total_tokens,
            "total_requests": total_requests,
            "by_provider": by_provider,
            "by_model": by_model,
        }
