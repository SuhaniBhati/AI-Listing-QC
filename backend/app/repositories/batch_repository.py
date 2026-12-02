"""Repository for BatchJob CRUD operations."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.batch_job import BatchJob


class BatchRepository:
    def create(self, db: Session, batch_id: str, total_products: int) -> BatchJob:
        obj = BatchJob(
            batch_id=batch_id,
            total_products=total_products,
            status="pending",
        )
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj

    def get_by_batch_id(self, db: Session, batch_id: str) -> BatchJob | None:
        return db.query(BatchJob).filter(BatchJob.batch_id == batch_id).first()

    def update(self, db: Session, batch: BatchJob, **kwargs) -> BatchJob:
        for key, value in kwargs.items():
            setattr(batch, key, value)
        db.commit()
        db.refresh(batch)
        return batch

    def mark_completed(self, db: Session, batch: BatchJob) -> BatchJob:
        batch.status = "completed"
        batch.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(batch)
        return batch

    def mark_failed(self, db: Session, batch: BatchJob) -> BatchJob:
        batch.status = "failed"
        batch.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(batch)
        return batch

    def mark_stale_interrupted(self, db: Session) -> int:
        """Mark any in-flight ('pending' or 'processing') batch jobs as 'interrupted' on startup."""
        stale = (
            db.query(BatchJob)
            .filter(BatchJob.status.in_(["pending", "processing"]))
            .all()
        )
        now = datetime.now(timezone.utc)
        for job in stale:
            job.status = "interrupted"
            job.completed_at = now
        if stale:
            db.commit()
        return len(stale)


batch_repository = BatchRepository()
