"""Export service for generating domain blocklists."""
import csv
import uuid
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.classification import Classification
from app.models.decision import Decision
from app.models.domain import Domain


def generate_hosts_format(domains: list[Domain]) -> str:
    """Generate StevenBlack hosts format content."""
    lines = [
        "# Donut-Hole Blocklist",
        f"# Generated: {datetime.utcnow().isoformat()}Z",
        f"# Domains: {len(domains)}",
        "",
    ]

    for domain in sorted(domains, key=lambda d: d.name):
        lines.append(f"0.0.0.0 {domain.name}")

    return "\n".join(lines)


def generate_csv_format(domains: list) -> str:
    """Generate CSV format content."""
    output = StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(["domain", "root_domain", "category", "confidence", "action", "query_count", "first_seen", "last_seen"])
    
    # Data rows
    for domain in sorted(domains, key=lambda d: d.name):
        category = domain.classification.category if domain.classification else ""
        confidence = domain.classification.confidence if domain.classification else ""
        action = domain.decision.action if domain.decision else ""
        
        writer.writerow([
            domain.name,
            domain.root_domain,
            category,
            confidence,
            action,
            domain.query_count,
            domain.first_seen.isoformat() if domain.first_seen else "",
            domain.last_seen.isoformat() if domain.last_seen else "",
        ])
    
    return output.getvalue()


class ExportService:
    """Service for generating domain exports."""

    async def generate_hosts_export(
        self, db: AsyncSession, action: str = "block", category: Optional[str] = None
    ) -> list[Domain]:
        """Generate hosts format export filtered by action and optionally by category."""
        query = select(Domain).join(Decision).where(Decision.action == action).order_by(Domain.name.asc())

        if category:
            query = query.join(Classification).where(Classification.category == category)

        result = await db.execute(query)
        return list(result.scalars().all())

    async def generate_csv_export(
        self, db: AsyncSession, action: str = "block", category: Optional[str] = None
    ) -> list[dict]:
        """Generate CSV export data filtered by action and optionally by category."""
        domains = await self.generate_hosts_export(db, action, category)
        
        return [
            {
                "domain": d.name,
                "root_domain": d.root_domain,
                "category": d.classification.category if d.classification else "",
                "confidence": d.classification.confidence if d.classification else 0,
                "action": d.decision.action if d.decision else "",
                "query_count": d.query_count,
            }
            for d in domains
        ]

    async def write_export_file(
        self, domains: list[Domain], format: str, export_id: uuid.UUID
    ) -> Path:
        """Write export content to file."""
        if format == "hosts":
            content = generate_hosts_format(domains)
        elif format == "csv":
            content = generate_csv_format(domains)
        else:
            raise ValueError(f"Unsupported format: {format}")

        export_dir = Path(settings.export_path)
        export_dir.mkdir(parents=True, exist_ok=True)

        filename = f"blocklist_{export_id}.{format}"
        filepath = export_dir / filename
        filepath.write_text(content)

        return filepath


# Global service instance
_export_service: Optional[ExportService] = None


def get_export_service() -> ExportService:
    """Get the global export service instance."""
    global _export_service
    if _export_service is None:
        _export_service = ExportService()
    return _export_service
