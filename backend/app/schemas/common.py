"""Shared Pydantic types used across multiple schemas."""

from __future__ import annotations
from pydantic import BaseModel
from typing import Any


class PaginationMeta(BaseModel):
    total: int
    page: int
    per_page: int
    total_pages: int


class PaginatedResponse(BaseModel):
    items: list[Any]
    meta: PaginationMeta
