"""Pydantic schemas for Listings."""

from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel
from datetime import datetime

from app.schemas.finding import FindingRead, FindingSummary


class QCStatus(str, Enum):
    pending = "pending"
    blocked = "blocked"
    manual_review = "manual_review"
    ready_to_publish = "ready_to_publish"


class ProcessingStatus(str, Enum):
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ListingRead(BaseModel):
    id: str
    listing_id: str
    product_name: str | None
    sku: str | None
    qc_status: QCStatus
    processing_status: ProcessingStatus
    llm_status: str = "ok"
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ListingDetail(ListingRead):
    original_content: str
    spec_sheet: dict[str, Any] | None
    findings: list[FindingRead] = []


class ListingCheckResponse(BaseModel):
    listing_id: str
    product_name: str | None
    sku: str | None
    qc_status: QCStatus
    processing_status: ProcessingStatus
    llm_status: str = "ok"
    summary: FindingSummary
    findings: list[FindingRead]
    message: str
