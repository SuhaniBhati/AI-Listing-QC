"""SQLAlchemy model for the Finding table."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, JSON, Float, Boolean, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class Finding(Base):
    __tablename__ = "findings"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id = Column(String(32), unique=True, nullable=False, index=True)
    listing_id = Column(String(64), ForeignKey("listings.listing_id", ondelete="CASCADE"), nullable=False, index=True)

    category = Column(
        SAEnum(
            "spec_mismatch",
            "unsupported_claim",
            "price_numbers",
            "internal_inconsistency",
            "missing_info",
            "policy_violation",
            name="finding_category_enum",
        ),
        nullable=False,
    )
    severity = Column(
        SAEnum("critical", "major", "minor", name="finding_severity_enum"),
        nullable=False,
    )

    listing_location = Column(JSON, nullable=False)   # {section, quote}
    evidence = Column(JSON, nullable=False)           # list of evidence objects

    explanation = Column(Text, nullable=False)
    suggested_fix = Column(Text, nullable=False)
    confidence_score = Column(Float, nullable=False)

    detected_by = Column(String(32), nullable=False, default="llm")

    # Verification
    is_verified = Column(Boolean, nullable=False, default=False)
    verification_notes = Column(Text, nullable=True)

    review_status = Column(
        SAEnum("pending", "approved", "rejected", name="finding_review_status_enum"),
        nullable=False,
        default="pending",
    )

    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    listing = relationship("Listing", back_populates="findings")
    reviews = relationship("Review", back_populates="finding", cascade="all, delete-orphan")
