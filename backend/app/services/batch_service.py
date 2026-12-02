"""Batch processing service with asyncio-based background processing and SSE."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.repositories.batch_repository import batch_repository
from app.repositories.listing_repository import listing_repository
from app.schemas.batch import BatchProductInput
from app.services.ingestion_service import ingest_spec_dict
from app.services.listing_service import listing_service
from app.services.parser_service import listing_parser
from app.utils.id_generator import generate_batch_id, generate_listing_id

logger = get_logger(__name__)

# In-memory progress store (sufficient for a local prototype without Redis)
_batch_progress: dict[str, dict[str, Any]] = {}


class BatchService:
    def create_batch_job(self, db: Session, total_products: int) -> str:
        """Create a batch job record and return the batch_id."""
        batch_id = generate_batch_id()
        batch_repository.create(db, batch_id=batch_id, total_products=total_products)
        _batch_progress[batch_id] = {
            "batch_id": batch_id,
            "total": total_products,
            "processed": 0,
            "successful": 0,
            "failed": 0,
            "current_product": None,
            "status": "pending",
            "completed": False,
        }
        return batch_id

    def get_batch_progress(self, batch_id: str) -> dict[str, Any] | None:
        return _batch_progress.get(batch_id)

    async def process_batch_async(
        self,
        batch_id: str,
        products: list[BatchProductInput],
        db_factory,  # callable that returns a new DB session
        max_concurrency: int = 2,
    ) -> None:
        """Process all products in the batch with bounded concurrency, updating progress."""
        progress = _batch_progress[batch_id]
        progress["status"] = "processing"

        db = db_factory()
        batch = batch_repository.get_by_batch_id(db, batch_id)
        if batch:
            batch_repository.update(db, batch, status="processing")

        semaphore = asyncio.Semaphore(max_concurrency)
        lock = asyncio.Lock()

        def _process_one_sync(product: BatchProductInput, idx: int) -> None:
            parsed = listing_parser.parse(product.listing_content)
            spec = ingest_spec_dict(product.spec_sheet)
            sku = product.product_id or spec.get("sku")
            db2 = db_factory()
            try:
                listing_service.run_qc(
                    db=db2,
                    listing_text=product.listing_content,
                    parsed_listing=parsed,
                    spec_sheet=spec,
                    sku=sku,
                )
            finally:
                db2.close()

        async def _worker(idx: int, product: BatchProductInput) -> None:
            product_id = product.product_id or f"product_{idx + 1}"
            async with semaphore:
                progress["current_product"] = product_id
                ok = False
                try:
                    await asyncio.to_thread(_process_one_sync, product, idx)
                    ok = True
                except Exception as e:
                    logger.error("Batch %s: product '%s' failed: %s", batch_id, product_id, e)

                async with lock:
                    if ok:
                        progress["successful"] += 1
                    else:
                        progress["failed"] += 1
                    progress["processed"] += 1
                    if batch:
                        batch_repository.update(
                            db, batch,
                            processed_products=progress["processed"],
                            successful_products=progress["successful"],
                            failed_products=progress["failed"],
                            current_product=product_id,
                            status="processing",
                        )

        await asyncio.gather(*(_worker(i, p) for i, p in enumerate(products)))

        # Mark complete
        progress["status"] = "completed"
        progress["completed"] = True
        progress["current_product"] = None

        if batch:
            batch_repository.mark_completed(db, batch)
        db.close()

    async def sse_stream(
        self, batch_id: str, db_factory=None, initial_batch=None
    ) -> AsyncGenerator[str, None]:
        """Stream SSE events for batch progress until completion (falls back to batch_jobs DB table)."""
        from app.core.database import SessionLocal

        factory = db_factory or SessionLocal
        terminal = {"completed", "failed", "interrupted"}
        first_iter = True

        while True:
            progress = _batch_progress.get(batch_id)
            if progress is not None:
                total = progress["total"] or 1
                pct = round((progress["processed"] / total) * 100, 1)
                payload = {
                    "batch_id": batch_id,
                    "total_products": progress["total"],
                    "processed_products": progress["processed"],
                    "successful_products": progress["successful"],
                    "failed_products": progress["failed"],
                    "current_product": progress["current_product"],
                    "progress_percent": pct,
                    "status": progress["status"],
                    "completed": progress["completed"],
                }
                yield f"data: {json.dumps(payload)}\n\n"
                if progress["completed"] or progress["status"] in terminal:
                    break
            else:
                if first_iter and initial_batch is not None:
                    batch = initial_batch
                else:
                    db = factory()
                    try:
                        batch = batch_repository.get_by_batch_id(db, batch_id)
                    finally:
                        db.close()

                if batch is None:
                    yield f"data: {json.dumps({'error': 'Batch not found'})}\n\n"
                    break

                total = max(batch.total_products, 1)
                pct = round((batch.processed_products / total) * 100, 1)
                is_done = batch.status in terminal
                payload = {
                    "batch_id": batch_id,
                    "total_products": batch.total_products,
                    "processed_products": batch.processed_products,
                    "successful_products": batch.successful_products,
                    "failed_products": batch.failed_products,
                    "current_product": batch.current_product,
                    "progress_percent": pct,
                    "status": batch.status,
                    "completed": is_done,
                }
                yield f"data: {json.dumps(payload)}\n\n"
                if is_done:
                    break

            first_iter = False
            await asyncio.sleep(1.0)


batch_service = BatchService()
