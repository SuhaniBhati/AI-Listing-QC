"""Pydantic schemas for batch processing."""

from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field
from datetime import datetime


class BatchStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    interrupted = "interrupted"


class BatchProductInput(BaseModel):
    listing_content: str = Field(..., description="Raw Markdown content of the product listing")
    spec_sheet: dict[str, Any] = Field(..., description="Parsed JSON specification sheet")
    product_id: str | None = Field(None, description="Optional product identifier for tracking")


class BatchCheckRequest(BaseModel):
    products: list[BatchProductInput] = Field(..., min_length=1, max_length=50)


class BatchJobRead(BaseModel):
    batch_id: str
    total_products: int
    processed_products: int
    successful_products: int
    failed_products: int
    status: BatchStatus
    current_product: str | None
    progress_percent: float
    created_at: datetime
    completed_at: datetime | None
    updated_at: datetime

    class Config:
        from_attributes = True


class BatchCreateResponse(BaseModel):
    batch_id: str
    total_products: int
    status: BatchStatus
    message: str
