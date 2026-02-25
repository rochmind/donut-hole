"""Decisions API routes."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.decision import Decision
from app.models.domain import Domain
from app.schemas.decision import DecisionCreate, DecisionResponse, DecisionList

router = APIRouter(prefix="/decisions", tags=["decisions"])


@router.get("", response_model=DecisionList)
async def list_decisions(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    action: Optional[str] = Query(None, description="Filter by action: block, allow, whitelist"),
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """List all decisions with pagination."""
    query = select(Decision).join(Domain)

    # Filter by action if provided
    if action and action in ["block", "allow", "whitelist"]:
        query = query.where(Decision.action == action)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Apply pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    decisions = result.scalars().all()

    return DecisionList(
        items=[DecisionResponse.model_validate(d) for d in decisions],
        pagination={
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit if limit > 0 else 0,
        },
    )


@router.get("/pending", response_model=DecisionList)
async def list_pending_decisions(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get domains without any decision (pending review)."""
    # Subquery for domains that have decisions
    decided_domain_ids = select(Decision.domain_id).distinct()

    # Query for domains without decisions
    query = (
        select(Domain).where(~Domain.id.in_(decided_domain_ids)).order_by(Domain.last_seen.desc())
    )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Apply pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    domains = result.scalars().all()

    # Convert domains to response format (they have no decision)
    items = []
    for domain in domains:
        items.append(
            DecisionResponse(
                id=domain.id,  # Use domain id as placeholder
                domain_id=domain.id,
                domain_name=domain.name,
                action="pending",
                created_at=domain.last_seen,
                updated_at=domain.last_seen,
            )
        )

    return DecisionList(
        items=items,
        pagination={
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit if limit > 0 else 0,
        },
    )


@router.post("", response_model=DecisionResponse, status_code=201)
async def create_decision(
    decision: DecisionCreate,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Create a decision for a domain."""
    # Check if domain exists
    result = await db.execute(select(Domain).where(Domain.id == decision.domain_id))
    domain = result.scalar_one_or_none()

    if not domain:
        raise HTTPException(status_code=404, detail="Domain not found")

    # Check if decision already exists for this domain
    existing_result = await db.execute(
        select(Decision).where(Decision.domain_id == decision.domain_id)
    )
    existing_decision = existing_result.scalar_one_or_none()

    if existing_decision:
        # Update existing decision
        existing_decision.action = decision.action_enum.value
        await db.commit()
        await db.refresh(existing_decision)
        return DecisionResponse.model_validate(existing_decision)
    else:
        # Create new decision
        new_decision = Decision(
            domain_id=decision.domain_id,
            action=decision.action_enum.value,
        )
        db.add(new_decision)
        await db.commit()
        await db.refresh(new_decision)
        return DecisionResponse.model_validate(new_decision)


@router.delete("/{decision_id}", status_code=204)
async def delete_decision(
    decision_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Delete a decision."""
    result = await db.execute(select(Decision).where(Decision.id == decision_id))
    decision = result.scalar_one_or_none()

    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")

    await db.delete(decision)
    await db.commit()
