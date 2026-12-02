"""SQLAlchemy model for the Review table."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class Review(Base):
    __tablename__ = "reviews"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id = Column(String(32), ForeignKey("findings.finding_id", ondelete="CASCADE"), nullable=False, index=True)

    decision = Column(
        SAEnum("approved", "rejected", name="review_decision_enum"),
        nullable=False,
    )
    comment = Column(Text, nullable=True)
    reviewer = Column(String(128), nullable=True, default="system")

    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    finding = relationship("Finding", back_populates="reviews")
