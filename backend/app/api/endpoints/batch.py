"""Batch processing API endpoints with SSE support."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db, SessionLocal
from app.core.exceptions import not_found, bad_request
from app.repositories.batch_repository import batch_repository
from app.schemas.batch import BatchCheckRequest, BatchCreateResponse, BatchJobRead, BatchStatus
from app.services.batch_service import batch_service

router = APIRouter()


@router.post("/batch/check", response_model=BatchCreateResponse, tags=["Batch"])
async def create_batch_job(
    request: BatchCheckRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Create a batch QC job for up to 50 products. Processing runs in the background."""
    if len(request.products) > settings.MAX_BATCH_SIZE:
        raise bad_request(f"Batch size exceeds maximum of {settings.MAX_BATCH_SIZE} products.")

    batch_id = batch_service.create_batch_job(db, total_products=len(request.products))

    # Launch background processing
    background_tasks.add_task(
        batch_service.process_batch_async,
        batch_id=batch_id,
        products=request.products,
        db_factory=SessionLocal,
    )

    return BatchCreateResponse(
        batch_id=batch_id,
        total_products=len(request.products),
        status=BatchStatus.pending,
        message=f"Batch job created. Processing {len(request.products)} product(s) in the background.",
    )


@router.get("/batch/{batch_id}", response_model=BatchJobRead, tags=["Batch"])
def get_batch_status(batch_id: str, db: Session = Depends(get_db)):
    """Return current status and progress of a batch job."""
    batch = batch_repository.get_by_batch_id(db, batch_id)
    if not batch:
        raise not_found("Batch job", batch_id)

    total = max(batch.total_products, 1)
    pct = round((batch.processed_products / total) * 100, 1)

    return BatchJobRead(
        batch_id=batch.batch_id,
        total_products=batch.total_products,
        processed_products=batch.processed_products,
        successful_products=batch.successful_products,
        failed_products=batch.failed_products,
        status=BatchStatus(batch.status),
        current_product=batch.current_product,
        progress_percent=pct,
        created_at=batch.created_at,
        completed_at=batch.completed_at,
        updated_at=batch.updated_at,
    )


@router.get("/batch/{batch_id}/events", tags=["Batch"])
async def batch_events(batch_id: str, db: Session = Depends(get_db)):
    """Stream Server-Sent Events for live batch progress (falls back to batch_jobs table)."""
    progress = batch_service.get_batch_progress(batch_id)
    batch = None
    if progress is None:
        batch = batch_repository.get_by_batch_id(db, batch_id)
        if batch is None:
            raise not_found("Batch job", batch_id)

    return StreamingResponse(
        batch_service.sse_stream(batch_id, initial_batch=batch),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
