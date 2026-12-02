"""Pydantic schemas for reviewer actions."""

from __future__ import annotations
from enum import Enum
from pydantic import BaseModel
from datetime import datetime


class ReviewDecision(str, Enum):
    approved = "approved"
    rejected = "rejected"


class ReviewCreate(BaseModel):
    decision: ReviewDecision
    comment: str | None = None
    reviewer: str | None = "human"


class ReviewRead(BaseModel):
    id: str
    finding_id: str
    decision: ReviewDecision
    comment: str | None
    reviewer: str | None
    created_at: datetime

    class Config:
        from_attributes = True
