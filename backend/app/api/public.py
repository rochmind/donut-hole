"""Public API routes exposed without authentication."""

from html import escape

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.gravity_service import (
    GravityServiceStaleError,
    GravitySnapshot,
    get_gravity_service,
)

router = APIRouter(tags=["public"])

_gravity_service = get_gravity_service()


def _render_gravity_snapshot(snapshot: GravitySnapshot) -> str:
    generated = f"{snapshot.generated_at.isoformat()}Z"
    lines = [
        "# Donut-Hole Blocklist",
        f"# Generated: {generated}",
        f"# Domains: {snapshot.domain_count}",
        f"# Hash: {snapshot.snapshot_hash[:8]}",
        "",
    ]

    lines.extend(f"0.0.0.0 {domain}" for domain in snapshot.domains)
    return "\n".join(lines)


@router.get("/gravity")
async def gravity_feed(request: Request, db: AsyncSession = Depends(get_db)) -> Response:
    """Serve the StevenBlack-formatted Pi-hole gravity feed."""
    try:
        snapshot = await _gravity_service.get_snapshot(db)
    except GravityServiceStaleError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    payload = _render_gravity_snapshot(snapshot)
    accept = request.headers.get("accept", "")
    wants_html = "text/html" in accept.lower()

    if wants_html:
        body = f"<pre>{escape(payload)}</pre>"
        response = HTMLResponse(content=body)
    else:
        response = PlainTextResponse(content=payload, media_type="text/plain")

    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Gravity-Generated-At"] = f"{snapshot.generated_at.isoformat()}Z"
    response.headers["X-Gravity-Domain-Count"] = str(snapshot.domain_count)
    response.headers["X-Gravity-Snapshot-Hash"] = snapshot.snapshot_hash
    response.headers["X-Gravity-Age-Seconds"] = str(snapshot.age_seconds)
    return response
