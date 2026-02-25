"""Gravity health and alerting endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.gravity_service import get_gravity_service

router = APIRouter(tags=["gravity"])


@router.get("/gravity/health")
async def gravity_health(_db: AsyncSession = Depends(get_db)) -> dict:
    """Health check for gravity feed with alert conditions."""
    service = get_gravity_service()
    snapshot = service._snapshot

    alerts: list[dict[str, str | float]] = []

    if snapshot and snapshot.generated_at:
        age_seconds = (datetime.utcnow() - snapshot.generated_at).total_seconds()
        age_hours = age_seconds / 3600
        if age_hours > 3:
            alerts.append(
                {
                    "alert": "cache_age_too_old",
                    "message": f"Gravity snapshot is {age_hours:.1f} hours old (>3h threshold)",
                    "severity": "warning",
                }
            )

    if not snapshot:
        alerts.append(
            {
                "alert": "no_snapshot",
                "message": "No gravity snapshot available",
                "severity": "critical",
            }
        )

    snapshot_payload = None
    if snapshot:
        snapshot_payload = {
            "generated_at": snapshot.generated_at.isoformat(),
            "domain_count": snapshot.domain_count,
            "age_seconds": (datetime.utcnow() - snapshot.generated_at).total_seconds(),
        }

    healthy = len([alert for alert in alerts if alert["severity"] == "critical"]) == 0

    return {
        "healthy": healthy,
        "alerts": alerts,
        "snapshot": snapshot_payload,
    }
