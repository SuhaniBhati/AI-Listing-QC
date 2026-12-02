"""Pydantic schemas for Findings."""

from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator
from datetime import datetime


class FindingCategory(str, Enum):
    spec_mismatch = "spec_mismatch"
    unsupported_claim = "unsupported_claim"
    price_numbers = "price_numbers"
    internal_inconsistency = "internal_inconsistency"
    missing_info = "missing_info"
    policy_violation = "policy_violation"


class FindingSeverity(str, Enum):
    critical = "critical"
    major = "major"
    minor = "minor"


class FindingReviewStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class EvidenceSource(str, Enum):
    spec_sheet = "spec_sheet"
    content_policy = "content_policy"
    listing_rules = "listing_rules"
    listing = "listing"


class ListingLocation(BaseModel):
    section: str
    quote: str


class Evidence(BaseModel):
    source: EvidenceSource
    path: str | None = None
    value: Any = None
    policy_id: str | None = None
    policy_text: str | None = None
    verified: bool = False


class FindingCreate(BaseModel):
    finding_id: str
    listing_id: str
    category: FindingCategory
    severity: FindingSeverity
    listing_location: ListingLocation
    evidence: list[Evidence]
    explanation: str
    suggested_fix: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    detected_by: str = "llm"
    review_status: FindingReviewStatus = FindingReviewStatus.pending

    @field_validator("evidence")
    @classmethod
    def evidence_not_empty(cls, v: list) -> list:
        if not v:
            raise ValueError("evidence must contain at least one item")
        return v


class FindingRead(FindingCreate):
    id: str
    is_verified: bool
    verification_notes: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class FindingSummary(BaseModel):
    total: int
    critical: int
    major: int
    minor: int
    by_category: dict[str, int]
