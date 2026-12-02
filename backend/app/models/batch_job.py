"""SQLAlchemy model for the BatchJob table."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Integer, DateTime, Enum as SAEnum

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = Column(String(64), unique=True, nullable=False, index=True)

    total_products = Column(Integer, nullable=False, default=0)
    processed_products = Column(Integer, nullable=False, default=0)
    successful_products = Column(Integer, nullable=False, default=0)
    failed_products = Column(Integer, nullable=False, default=0)

    # pending | processing | completed | failed | interrupted
    status = Column(
        SAEnum("pending", "processing", "completed", "failed", "interrupted", name="batch_status_enum"),
        nullable=False,
        default="pending",
    )
    current_product = Column(String(256), nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)
