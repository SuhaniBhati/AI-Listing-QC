"""SQLAlchemy model for the Listing table."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, JSON, Enum as SAEnum
from sqlalchemy.orm import relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class Listing(Base):
    __tablename__ = "listings"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    listing_id = Column(String(64), unique=True, nullable=False, index=True)
    product_name = Column(String(255), nullable=True)
    sku = Column(String(128), nullable=True, index=True)
    original_content = Column(Text, nullable=False)
    spec_sheet = Column(JSON, nullable=True)

    # Overall QC status: blocked | manual_review | ready_to_publish | pending
    qc_status = Column(
        SAEnum("pending", "blocked", "manual_review", "ready_to_publish", name="qc_status_enum"),
        nullable=False,
        default="pending",
    )
    # Processing status: processing | completed | failed
    processing_status = Column(
        SAEnum("processing", "completed", "failed", name="processing_status_enum"),
        nullable=False,
        default="processing",
    )
    # LLM call status: ok | failed
    llm_status = Column(String(16), nullable=False, default="ok")

    batch_id = Column(String(64), nullable=True, index=True)

    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    findings = relationship("Finding", back_populates="listing", cascade="all, delete-orphan")
