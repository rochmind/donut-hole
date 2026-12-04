"""Domains API routes."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.classification import Classification
from app.models.decision import Decision
from app.models.device_queries import DeviceQueries
from app.models.domain import Domain
from app.schemas.domain import (
    DeviceQueryRow,
    DomainBulkCategory,
    DomainBulkDecision,
    DomainBulkDecisionResponse,
    DomainList,
    DomainResponse,
    QueryTimelineRow,
    SimilarDomainRow,
)
from app.schemas.classification import ClassifyDomainResponse, ClassificationResponse
from app.schemas.decision import DecisionCreate, DecisionResponse
from app.services.classification import normalize_category
from app.services.ingestion import DomainIngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/domains", tags=["domains"])

VALID_SORT_FIELDS = {
    "name",
    "query_count",
    "created_at",
    "category",
    "confidence",
    "last_seen",
    "first_seen",
}
VALID_SORT_ORDERS = {"asc", "desc"}
STATUS_WHITELIST = {"pending", "blocked", "allowed"}


def _serialize_domain_for_list(domain_obj: Domain) -> dict:
    if domain_obj.classification:
        domain_obj.classification.category = normalize_category(domain_obj.classification.category)

    return {
        "id": domain_obj.id,
        "name": domain_obj.name,
        "root_domain": domain_obj.root_domain,
        "first_seen": domain_obj.first_seen,
        "last_seen": domain_obj.last_seen,
        "query_count": domain_obj.query_count,
        "query_trend": domain_obj.query_trend,
        "source": domain_obj.source,
        "created_at": domain_obj.created_at,
        "classification": domain_obj.classification,
        "decision": domain_obj.decision,
    }


@router.post("/ingest")
async def ingest_domains(
    period_seconds: Optional[int] = Query(
        None,
        description="Custom lookback period in seconds (max 30 days)",
        ge=1,
        le=2592000,
    ),
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Manually trigger domain ingestion from Pi-hole."""
    if period_seconds is not None:
        if period_seconds < 1:
            raise HTTPException(400, "period_seconds must be at least 1")
        if period_seconds > 2592000:
            raise HTTPException(
                400,
                "period_seconds cannot exceed 30 days (2592000 seconds)",
            )
        from_time = datetime.utcnow() - timedelta(seconds=period_seconds)
        logger.info(
            "manual_ingestion_override",
            extra={
                "event_id": "ingest.override",
                "period_seconds": period_seconds,
                "from_time": from_time.isoformat(),
            },
        )
    else:
        from_time = None

    logger.info(
        "Manual domain ingestion triggered by user",
        extra={
            "period_seconds": period_seconds,
            "default_window": from_time is None,
        },
    )

    service = DomainIngestionService()
    timeout_seconds = min(300, max(60, period_seconds // 100)) if period_seconds else 60

    try:
        result = await asyncio.wait_for(
            service.ingest_domains(db, from_time=from_time),
            timeout=timeout_seconds,
        )
        imported = result.get("imported", 0) if isinstance(result, dict) else result
        analyzed = await service.analyze_pending_domains(db)
        logger.info(
            "historical_ingestion_triggered",
            extra={
                "event_id": "ingest.hist",
                "period_seconds": period_seconds,
                "default_fallback": period_seconds is None,
                "imported": imported,
            },
        )
        return {
            "message": f"Successfully ingested {imported} domains, analyzed {analyzed}",
            "count": imported,
            "analyzed": analyzed,
            "period_seconds": period_seconds,
            "window": "custom" if period_seconds else "default",
        }
    except asyncio.TimeoutError:
        logger.error("ingestion_timeout", extra={"period_seconds": period_seconds})
        raise HTTPException(504, "Ingestion timed out - try a smaller period")
    except Exception as e:
        logger.error(f"Domain ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze")
async def analyze_all_domains(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Analyze all unclassified domains using LLM."""
    logger.info("Manual domain analysis triggered by user")
    service = DomainIngestionService()
    try:
        analyzed = await service.analyze_pending_domains(db)
        return {"message": f"Successfully analyzed {analyzed} domains", "analyzed": analyzed}
    except Exception as e:
        logger.error(f"Domain analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=DomainList)
async def list_domains(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    sort: str = Query("name"),
    order: str = Query("asc"),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    device: Optional[str] = Query(None),
    group: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """List all domains with pagination."""
    normalized_sort = sort.strip().lower()
    normalized_order = order.strip().lower()

    if normalized_sort not in VALID_SORT_FIELDS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort field '{sort}'. Allowed: {', '.join(sorted(VALID_SORT_FIELDS))}",
        )

    if normalized_order not in VALID_SORT_ORDERS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid order '{order}'. Allowed: {', '.join(sorted(VALID_SORT_ORDERS))}",
        )

    normalized_status = None
    if status:
        normalized_status = status.strip().lower()
        if normalized_status not in STATUS_WHITELIST:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Invalid status '{status}'. Allowed: {', '.join(sorted(STATUS_WHITELIST))}"
                ),
            )

    search_query = None
    if search is not None:
        trimmed_search = search.strip()
        if not trimmed_search:
            raise HTTPException(status_code=422, detail="Search value must not be empty")
        if len(trimmed_search) > 255:
            raise HTTPException(
                status_code=422,
                detail="Search value cannot exceed 255 characters",
            )
        search_query = trimmed_search

    query = select(Domain).options(
        selectinload(Domain.classification), selectinload(Domain.decision)
    )
    classification_joined = False
    decision_joined = False

    if normalized_sort in {"category", "confidence"}:
        query = query.outerjoin(Classification)
        classification_joined = True

    # Filter by category if provided
    if category:
        requested_categories = [value.strip() for value in category.split(",") if value.strip()]

        if not requested_categories:
            raise HTTPException(status_code=422, detail="Category value must not be empty")

        if not classification_joined:
            query = query.outerjoin(Classification)
            classification_joined = True

        lowered_categories = [value.lower() for value in requested_categories]
        query = query.where(func.lower(Classification.category).in_(lowered_categories))

    if device is not None:
        trimmed_device = device.strip()
        if not trimmed_device:
            raise HTTPException(status_code=422, detail="Device value must not be empty")
        query = query.where(
            Domain.device_queries.any(DeviceQueries.device_name == trimmed_device)
        )

    if normalized_status:
        if not decision_joined:
            query = query.outerjoin(Decision)
            decision_joined = True

        if normalized_status == "pending":
            query = query.where(Decision.id.is_(None))
        elif normalized_status == "blocked":
            query = query.where(Decision.action == "block")
        elif normalized_status == "allowed":
            query = query.where(Decision.action == "allow")

    if search_query:
        query = query.where(Domain.name.ilike(f"%{search_query}%"))

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Apply sorting
    if normalized_sort == "category":
        sort_column = Classification.category
    elif normalized_sort == "confidence":
        sort_column = Classification.confidence
    elif normalized_sort == "last_seen":
        sort_column = Domain.last_seen
    else:
        sort_column = getattr(Domain, normalized_sort)

    if normalized_order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    # Apply pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    domains = list(result.scalars().all())

    # Build groups if requested
    groups = None
    if group == "root":
        group_query = (
            select(Domain.root_domain, func.count().label("count"))
            .group_by(Domain.root_domain)
            .order_by(func.count().desc())
        )
        group_result = await db.execute(group_query)
        groups = [{"root_domain": row.root_domain, "count": row.count} for row in group_result]

    serialized = [_serialize_domain_for_list(domain_obj) for domain_obj in domains]

    return DomainList(
        items=[DomainResponse.model_validate(data) for data in serialized],
        pagination={
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit,
        },
        groups=groups,
    )


@router.get("/devices", response_model=list[str])
async def list_domain_devices(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """List distinct device names ordered by total query count."""
    result = await db.execute(
        select(DeviceQueries.device_name)
        .group_by(DeviceQueries.device_name)
        .order_by(func.sum(DeviceQueries.query_count).desc(), DeviceQueries.device_name.asc())
    )
    return [row[0] for row in result.all()]


@router.get("/stats", response_model=dict)
async def get_domain_stats(
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get domain statistics."""
    total = await db.scalar(select(func.count(Domain.id))) or 0

    # By category
    category_query = select(Classification.category, func.count().label("count")).group_by(
        Classification.category
    )
    category_result = await db.execute(category_query)
    by_category = {row.category: row.count for row in category_result}

    # By decision
    decision_query = select(Decision.action, func.count().label("count")).group_by(Decision.action)
    decision_result = await db.execute(decision_query)
    by_decision = {row.action: row.count for row in decision_result}

    return {
        "total": total,
        "by_category": by_category,
        "by_decision": by_decision,
    }


@router.post("/bulk-decision", response_model=DomainBulkDecisionResponse)
async def bulk_decision(
    decision: DomainBulkDecision,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Apply decision to multiple domains."""
    normalized_action = decision.action.lower()
    unique_ids = set(decision.domain_ids)

    result = await db.execute(
        select(Domain).options(selectinload(Domain.decision)).where(Domain.id.in_(unique_ids))
    )
    domains = result.scalars().all()

    if len(domains) != len(unique_ids):
        found_ids = {domain.id for domain in domains}
        missing = sorted(str(domain_id) for domain_id in unique_ids - found_ids)
        raise HTTPException(
            status_code=404,
            detail=f"Domains not found: {', '.join(missing)}",
        )

    try:
        for domain in domains:
            if domain.decision:
                domain.decision.action = normalized_action
            else:
                new_decision = Decision(domain_id=domain.id, action=normalized_action)
                db.add(new_decision)

        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return DomainBulkDecisionResponse(updated=len(domains))


@router.post("/bulk-category", response_model=DomainBulkDecisionResponse)
async def bulk_category(
    payload: DomainBulkCategory,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Apply category to multiple domains."""
    raw_category = payload.category.strip()
    if not raw_category:
        raise HTTPException(status_code=422, detail="Category is required")

    normalized = normalize_category(raw_category)
    unique_ids = set(payload.domain_ids)

    result = await db.execute(
        select(Domain).options(selectinload(Domain.classification)).where(Domain.id.in_(unique_ids))
    )
    domains = result.scalars().all()

    if len(domains) != len(unique_ids):
        found_ids = {domain.id for domain in domains}
        missing = sorted(str(domain_id) for domain_id in unique_ids - found_ids)
        raise HTTPException(
            status_code=404,
            detail=f"Domains not found: {', '.join(missing)}",
        )

    try:
        for domain in domains:
            if domain.classification:
                domain.classification.category = normalized
                domain.classification.confidence = 100
                domain.classification.reasoning = "Manually categorized by user"
                domain.classification.llm_provider = "manual"
                domain.classification.llm_model = "user"
            else:
                domain.classification = Classification(
                    domain_id=domain.id,
                    category=normalized,
                    confidence=100,
                    reasoning="Manually categorized by user",
                    llm_provider="manual",
                    llm_model="user",
                )
                db.add(domain.classification)

        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return DomainBulkDecisionResponse(updated=len(domains))


@router.get("/{domain_id}", response_model=DomainResponse)
async def get_domain(
    domain_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Get domain details with classification and decision."""
    result = await db.execute(
        select(Domain)
        .options(
            selectinload(Domain.classification),
            selectinload(Domain.decision),
            selectinload(Domain.device_queries),
            selectinload(Domain.query_timelines),
        )
        .where(Domain.id == domain_id)
    )
    domain = result.scalar_one_or_none()

    if not domain:
        raise HTTPException(status_code=404, detail="Domain not found")

    classification_category = None
    if domain.classification and domain.classification.category:
        classification_category = domain.classification.category

    similar_conditions = [Domain.root_domain == domain.root_domain]
    if classification_category:
        similar_conditions.append(Classification.category == classification_category)

    similar_candidates = []
    if similar_conditions:
        similar_query = (
            select(Domain)
            .options(selectinload(Domain.classification))
            .outerjoin(Classification)
            .where(
                Domain.id != domain.id,
                or_(*similar_conditions),
            )
            .order_by(
                Domain.query_count.desc(),
                Classification.confidence.desc().nullslast(),
                Domain.name.asc(),
            )
            .limit(20)
        )
        similar_result = await db.execute(similar_query)
        similar_candidates = list(similar_result.scalars().unique().all())

    def _score(candidate: Domain) -> int:
        base = candidate.classification.confidence if candidate.classification else 0
        activity_bonus = min(20, candidate.query_count // 10)
        root_bonus = 10 if candidate.root_domain == domain.root_domain else 0
        return min(100, base + activity_bonus + root_bonus)

    similar_domains = [
        SimilarDomainRow(
            domain=candidate.name,
            category=candidate.classification.category if candidate.classification else None,
            confidence=candidate.classification.confidence if candidate.classification else None,
            score=_score(candidate),
        )
        for candidate in similar_candidates[:10]
    ]

    device_rows = sorted(domain.device_queries, key=lambda dq: (-dq.query_count, dq.device_name))
    device_queries = [
        DeviceQueryRow(
            device_name=dq.device_name,
            query_count=dq.query_count,
            first_seen=dq.first_seen,
            last_seen=dq.last_seen,
        )
        for dq in device_rows
    ]

    timeline_rows = sorted(domain.query_timelines, key=lambda tl: tl.period_start)
    query_timelines = [
        QueryTimelineRow(
            period_start=tl.period_start,
            period_type=tl.period_type,
            query_count=tl.query_count,
        )
        for tl in timeline_rows
    ]

    response = DomainResponse.model_validate(domain)
    if response.classification:
        response.classification.category = normalize_category(response.classification.category)
    response.similar_domains = similar_domains
    response.device_queries = device_queries
    response.query_timelines = query_timelines

    return response


@router.post("/{domain_id}/classify", response_model=ClassifyDomainResponse)
async def classify_domain(
    domain_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Classify a domain using LLM."""
    from app.services.classification import ClassificationService

    service = ClassificationService()
    classification = await service.classify_domain(domain_id, db)

    return ClassifyDomainResponse(
        classification=ClassificationResponse.model_validate(
            {
                "id": classification.id,
                "domain_id": classification.domain_id,
                "category": normalize_category(classification.category),
                "confidence": classification.confidence,
                "reasoning": classification.reasoning,
                "llm_provider": classification.llm_provider,
                "llm_model": classification.llm_model,
                "created_at": classification.created_at,
                "updated_at": getattr(classification, "updated_at", None),
            }
        ),
        message="Domain classified successfully",
    )


@router.post("/{domain_id}/decision", response_model=DecisionResponse)
async def create_decision(
    domain_id: UUID,
    decision: DecisionCreate,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Create, update, or toggle a decision for a domain."""
    from sqlalchemy.orm import selectinload

    # Check if domain exists - eager load decision relationship
    result = await db.execute(
        select(Domain).options(selectinload(Domain.decision)).where(Domain.id == domain_id)
    )
    domain = result.scalar_one_or_none()

    if not domain:
        raise HTTPException(status_code=404, detail="Domain not found")

    # Toggle logic: if domain already has this decision, clear it
    if domain.decision and domain.decision.action == decision.action:
        # Toggle off - delete the decision
        await db.delete(domain.decision)
        await db.commit()
        # Return 204 No Content
        raise HTTPException(status_code=204, detail="Decision removed")
    else:
        # Set new decision (create or update)
        if domain.decision:
            domain.decision.action = decision.action
        else:
            new_decision = Decision(domain_id=domain_id, action=decision.action)
            db.add(new_decision)
        await db.commit()
        await db.refresh(domain)
        return DecisionResponse.model_validate(domain.decision)


@router.patch("/{domain_id}/classification", response_model=ClassificationResponse)
async def update_domain_classification(
    domain_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    user: str = Depends(get_current_user),
):
    """Manually override or set a domain classification category."""
    from sqlalchemy.orm import selectinload

    raw_category = (payload.get("category") or "").strip()
    if not raw_category:
        raise HTTPException(status_code=422, detail="Category is required")

    normalized = normalize_category(raw_category)
    result = await db.execute(
        select(Domain).options(selectinload(Domain.classification)).where(Domain.id == domain_id)
    )
    domain = result.scalar_one_or_none()
    if not domain:
        raise HTTPException(status_code=404, detail="Domain not found")

    if domain.classification:
        domain.classification.category = normalized
        domain.classification.confidence = 100
        domain.classification.reasoning = "Manually categorized by user"
        domain.classification.llm_provider = "manual"
        domain.classification.llm_model = "user"
    else:
        domain.classification = Classification(
            domain_id=domain_id,
            category=normalized,
            confidence=100,
            reasoning="Manually categorized by user",
            llm_provider="manual",
            llm_model="user",
        )
        db.add(domain.classification)

    await db.commit()
    await db.refresh(domain.classification)
    return ClassificationResponse.model_validate(
        {
            "id": domain.classification.id,
            "domain_id": domain.classification.domain_id,
            "category": normalized,
            "confidence": domain.classification.confidence,
            "reasoning": domain.classification.reasoning,
            "llm_provider": domain.classification.llm_provider,
            "llm_model": domain.classification.llm_model,
            "created_at": domain.classification.created_at,
            "updated_at": getattr(domain.classification, "updated_at", None),
        }
    )
