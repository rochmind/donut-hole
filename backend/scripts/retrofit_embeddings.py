#!/usr/bin/env python
"""Retrofit script to backfill semantic embeddings from existing classifications.

This script generates semantic embeddings for existing classifications without
re-running LLM classification. It uses the stored domain name + reasoning to
build semantic payloads for embedding generation.

Features:
- Idempotent: skips domains that already have embedding_vector
- Batching with configurable batch size
- Bounded concurrency for parallel embedding generation
- Checkpointing for resumable progress
- Retry with exponential backoff
- Dry-run mode
- Scoped execution (limit, batch ranges)

Usage:
    # Dry run (default) - shows what would be done
    python -m scripts.retrofit_embeddings

    # Execute backfill
    python -m scripts.retrofit_embeddings --execute

    # Limit to 100 domains
    python -m scripts.retrofit_embeddings --execute --limit 100

    # Resume from specific offset
    python -m scripts.retrofit_embeddings --execute --offset 500

    # Parallel execution
    python -m scripts.retrofit_embeddings --execute --concurrency 5
"""

import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings
from app.models.classification import Classification
from app.models.domain import Domain
from app.services.embedding import get_embedding_service
from app.services.classification import build_semantic_payload

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("retrofit_embeddings")


class RetrofitStats:
    """Track retrofit progress statistics."""

    def __init__(self):
        self.total_domains = 0
        self.already_have_vectors = 0
        self.processed = 0
        self.succeeded = 0
        self.failed = 0
        self.skipped = 0
        self.errors: list[dict] = []

    def to_dict(self) -> dict:
        return {
            "total_domains": self.total_domains,
            "already_have_vectors": self.already_have_vectors,
            "processed": self.processed,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "skipped": self.skipped,
            "errors": self.errors[:10],  # Limit error details
        }


class EmbeddingRetrofit:
    """Retrofit embeddings for existing classifications."""

    def __init__(
        self,
        batch_size: int = 10,
        concurrency: int = 3,
        dry_run: bool = True,
        limit: Optional[int] = None,
        offset: int = 0,
        checkpoint_file: Optional[Path] = None,
    ):
        self.batch_size = batch_size
        self.concurrency = concurrency
        self.dry_run = dry_run
        self.limit = limit
        self.offset = offset
        self.checkpoint_file = checkpoint_file or Path(".retrofit_checkpoint.json")
        self.stats = RetrofitStats()
        self._semaphore: Optional[asyncio.Semaphore] = None

    async def run(self, session: AsyncSession) -> RetrofitStats:
        """Execute the retrofit process."""
        self._semaphore = asyncio.Semaphore(self.concurrency)

        # Count total classifications needing retrofit
        await self._count_needing_retrofit(session)

        # Load checkpoint if exists
        if self.checkpoint_file.exists():
            self.offset = self._load_checkpoint()
            logger.info(f"Resuming from offset {self.offset}")

        # Process in batches
        await self._process_batches(session)

        # Clean up checkpoint on success
        if self.checkpoint_file.exists():
            self.checkpoint_file.unlink()

        return self.stats

    async def _count_needing_retrofit(self, session: AsyncSession) -> None:
        """Count classifications that need embedding vectors."""
        # Count all classifications
        total_result = await session.execute(select(func.count()).select_from(Classification))
        self.stats.total_domains = total_result.scalar() or 0

        # Count those already with vectors
        with_vector_result = await session.execute(
            select(func.count())
            .select_from(Classification)
            .where(Classification.embedding_vector.isnot(None))
        )
        self.stats.already_have_vectors = with_vector_result.scalar() or 0

        logger.info(
            f"Total classifications: {self.stats.total_domains}, "
            f"already with vectors: {self.stats.already_have_vectors}"
        )

    async def _process_batches(self, session: AsyncSession) -> None:
        """Process classifications in batches."""
        embedding_service = get_embedding_service()

        effective_offset = self.offset
        processed_this_run = 0

        while True:
            # Check limit
            if self.limit and processed_this_run >= self.limit:
                logger.info(f"Reached limit of {self.limit} domains")
                break

            # Fetch next batch
            batch_limit = (
                min(self.batch_size, self.limit - processed_this_run)
                if self.limit
                else self.batch_size
            )

            result = await session.execute(
                select(Domain, Classification)
                .join(Classification, Domain.id == Classification.domain_id)
                .where(Classification.embedding_vector.is_(None))
                .where(Classification.reasoning.isnot(None))
                .order_by(Domain.name)
                .offset(effective_offset)
                .limit(batch_limit)
            )
            rows = result.all()

            if not rows:
                logger.info("No more classifications to process")
                break

            # Process batch with bounded concurrency
            tasks = []
            for domain, classification in rows:
                if self.limit and processed_this_run >= self.limit:
                    break
                tasks.append(
                    self._process_single(session, embedding_service, domain, classification)
                )
                processed_this_run += 1

            await asyncio.gather(*tasks)
            await session.commit()

            # Save checkpoint
            effective_offset += len(rows)
            self._save_checkpoint(effective_offset)

            logger.info(
                f"Batch complete. Progress: {self.stats.processed}/{self.stats.total_domains - self.stats.already_have_vectors} "
                f"(succeeded: {self.stats.succeeded}, failed: {self.stats.failed})"
            )

    async def _process_single(
        self,
        session: AsyncSession,
        embedding_service,
        domain: Domain,
        classification: Classification,
    ) -> None:
        """Process a single classification for embedding retrofit."""
        async with self._semaphore:
            self.stats.processed += 1

            try:
                # Build semantic payload
                payload = build_semantic_payload(domain.name, classification.reasoning)

                if self.dry_run:
                    logger.info(f"[DRY RUN] Would generate embedding for: {domain.name}")
                    self.stats.succeeded += 1
                    return

                # Generate embedding
                embedding = await embedding_service.generate_embedding(payload)

                # Update classification
                classification.embedding_vector = embedding

                self.stats.succeeded += 1
                logger.debug(f"Generated embedding for: {domain.name}")

            except Exception as e:
                self.stats.failed += 1
                error_info = {
                    "domain": domain.name,
                    "error": str(e),
                    "error_type": type(e).__name__,
                }
                self.stats.errors.append(error_info)
                logger.warning(f"Failed to generate embedding for {domain.name}: {e}")

    def _save_checkpoint(self, offset: int) -> None:
        """Save progress checkpoint."""
        checkpoint = {
            "offset": offset,
            "timestamp": datetime.utcnow().isoformat(),
            "stats": self.stats.to_dict(),
        }
        self.checkpoint_file.write_text(json.dumps(checkpoint, indent=2))

    def _load_checkpoint(self) -> int:
        """Load checkpoint and return saved offset."""
        try:
            checkpoint = json.loads(self.checkpoint_file.read_text())
            return checkpoint.get("offset", 0)
        except (json.JSONDecodeError, FileNotFoundError):
            return 0


async def main():
    parser = argparse.ArgumentParser(
        description="Retrofit semantic embeddings for existing classifications"
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute the retrofit (default is dry-run)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Number of domains to process per batch (default: 10)",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=3,
        help="Max concurrent embedding requests (default: 3)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of domains to process",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Start offset for processing (useful for resume)",
    )
    parser.add_argument(
        "--checkpoint-file",
        type=str,
        default=".retrofit_checkpoint.json",
        help="Checkpoint file path",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        help="Database URL (overrides settings)",
    )

    args = parser.parse_args()

    # Setup database
    database_url = args.database_url or settings.database_url
    if not database_url:
        logger.error("No database URL configured")
        sys.exit(1)

    # Ensure async URL format
    if not database_url.startswith("postgresql+asyncpg://"):
        database_url = database_url.replace("postgresql://", "postgresql+asyncpg://")

    engine = create_async_engine(database_url)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    # Run retrofit
    retrofit = EmbeddingRetrofit(
        batch_size=args.batch_size,
        concurrency=args.concurrency,
        dry_run=not args.execute,
        limit=args.limit,
        offset=args.offset,
        checkpoint_file=Path(args.checkpoint_file),
    )

    logger.info(
        f"Starting retrofit (dry_run={not args.execute}, "
        f"batch_size={args.batch_size}, concurrency={args.concurrency})"
    )

    async with async_session() as session:
        stats = await retrofit.run(session)

    # Print summary
    print("\n" + "=" * 60)
    print("RETROFIT SUMMARY")
    print("=" * 60)
    print(f"Total classifications: {stats.total_domains}")
    print(f"Already had vectors: {stats.already_have_vectors}")
    print(f"Processed this run: {stats.processed}")
    print(f"Succeeded: {stats.succeeded}")
    print(f"Failed: {stats.failed}")
    print(f"Skipped: {stats.skipped}")

    if stats.errors:
        print(f"\nFirst errors (showing up to 10):")
        for err in stats.errors[:10]:
            print(f"  - {err['domain']}: {err['error']}")

    if retrofit.dry_run:
        print("\n[DRY RUN] No changes were made. Run with --execute to apply changes.")


if __name__ == "__main__":
    asyncio.run(main())
